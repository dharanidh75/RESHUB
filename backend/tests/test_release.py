from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from app.routers.health import router
from app.services.readiness import Readiness
from app.core import settings


class ReleaseTests(TestCase):
    def test_probe(self):
        with TemporaryDirectory() as tmp:
            engine = create_engine("sqlite://")
            self.addCleanup(engine.dispose)
            vector = Mock()
            app = FastAPI()
            app.include_router(router)
            probe = Readiness(engine, vector, (Path(tmp),))
            app.state.readiness = probe
            client = TestClient(app)
            self.assertEqual(client.get("/ready").json(), {"status": "ready"})
            vector.return_value.heartbeat.side_effect = RuntimeError("private")
            with self.assertLogs("app.services.readiness") as logs:
                response = client.get("/ready")
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("private", response.text + str(logs.output))
                vector.return_value.heartbeat.side_effect = None
                probe.paths = (Path(tmp) / "missing",)
                self.assertFalse(probe.ready())
                with patch.object(engine, "connect", side_effect=OSError):
                    self.assertFalse(probe.ready())
            self.assertIn("stage=database", logs.output[-1])

    @patch.dict("os.environ", CORS_ORIGINS="https://app.example.org")
    def test_production(self):
        with patch.multiple(settings, PRODUCTION=True, DATABASE_URL="postgresql://db/test",
                            GROQ_KEY="test", FIREBASE_PATH="fixture", CHROMA_KEY=None,
                            ORIGINS=["https://app.example.org"]):
            settings.validate_production()
            for key, value in (("ORIGINS", ["http://localhost"]), ("DATABASE_URL", "sqlite://"),
                               ("GROQ_KEY", None), ("ORIGINS", ["https://*.example.org"])):
                with patch.object(settings, key, value), self.assertRaises(RuntimeError):
                    settings.validate_production()

    def test_unversioned_database_cannot_serve_production(self):
        from app.db.health import require_head
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        with self.assertRaisesRegex(RuntimeError, "prepare_db"):
            require_head(engine)
