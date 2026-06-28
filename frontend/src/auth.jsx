import { useState, useEffect } from "react";
import { useNavigate, useSearchParams, Link } from "react-router-dom";
import { api, saveAuth } from "./api";
import "./auth.css";

// ── Custom Premium Styled Icons (Apple-like) ────────────────────────────────
const TodoCard = () => (
  <div className="premium-icon-card todo-card">
    <div className="todo-header">To-do list</div>
    <div className="todo-row"><span className="todo-check">✓</span><span className="todo-line"></span></div>
    <div className="todo-row"><span className="todo-check">✓</span><span className="todo-line"></span></div>
    <div className="todo-row"><span className="todo-box"></span><span className="todo-line short"></span></div>
  </div>
);

const FolderPremium = ({ color = "#a6c8df", badge }) => (
  <div className="premium-folder" style={{ '--folder-color': color }}>
    <div className="folder-back"></div>
    <div className="folder-front">
      {badge && <div className="folder-badge">{badge}</div>}
    </div>
  </div>
);

const DocumentPremium = ({ type, color = "#2b6777" }) => (
  <div className="premium-document">
    <div className="doc-fold"></div>
    <div className="doc-badge" style={{ background: color }}>{type}</div>
    <div className="doc-lines">
      <div className="doc-line"></div>
      <div className="doc-line"></div>
      <div className="doc-line short"></div>
    </div>
  </div>
);

const StickyNote = () => (
  <div className="premium-sticky">
    <div className="sticky-line"></div>
    <div className="sticky-line"></div>
    <div className="sticky-line short"></div>
  </div>
);

// ── Cute 3D Standing Robot Character ───────────────────────────────────────────
const RobotCharacter = ({ eyesClosed }) => (
  <svg viewBox="0 0 200 240" style={{ width: 180, height: 216, overflow: 'visible', filter: 'drop-shadow(0 12px 16px rgba(0,0,0,0.12))' }}>
    <defs>
      {/* Cyan-tinted ambient white gloss to perfectly match the auth-page background */}
      <linearGradient id="white-gloss" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stopColor="#ffffff" />
        <stop offset="50%" stopColor="#dce8f0" />
        <stop offset="100%" stopColor="#b4cadb" />
      </linearGradient>
      
      {/* Sleek visor with a deep cyan/teal tint */}
      <linearGradient id="visor-gloss" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stopColor="#2c3742" />
        <stop offset="50%" stopColor="#12171c" />
        <stop offset="100%" stopColor="#05080a" />
      </linearGradient>
      
      {/* Dark mechanical joints matching the ResHub primary dark teal */}
      <linearGradient id="dark-joint" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stopColor="#2b6777" />
        <stop offset="100%" stopColor="#153b47" />
      </linearGradient>

      {/* Radiant yellow eye glow */}
      <radialGradient id="eye-glow" cx="50%" cy="50%" r="50%">
        <stop offset="0%" stopColor="#ffffff" />
        <stop offset="20%" stopColor="#fffacd" />
        <stop offset="60%" stopColor="#f6e05e" />
        <stop offset="100%" stopColor="transparent" />
      </radialGradient>
    </defs>

    {/* Shadow */}
    <ellipse cx="100" cy="235" rx="45" ry="8" fill="rgba(0,0,0,0.15)" />

    {/* Ears */}
    {/* Left Ear */}
    <path d="M 40 80 Q 25 90 40 110" stroke="#f6e05e" strokeWidth="6" fill="none" strokeLinecap="round" />
    <path d="M 40 75 Q 15 90 40 115" stroke="url(#white-gloss)" strokeWidth="12" fill="none" strokeLinecap="round" />
    {/* Right Ear */}
    <path d="M 160 80 Q 175 90 160 110" stroke="#f6e05e" strokeWidth="6" fill="none" strokeLinecap="round" />
    <path d="M 160 75 Q 185 90 160 115" stroke="url(#white-gloss)" strokeWidth="12" fill="none" strokeLinecap="round" />

    {/* Head */}
    <ellipse cx="100" cy="85" rx="72" ry="62" fill="url(#white-gloss)" />

    {/* Visor */}
    <path d="M 48 75 Q 100 55 152 75 Q 158 110 135 125 Q 100 135 65 125 Q 42 110 48 75 Z" fill="url(#visor-gloss)" />
    {/* Visor Specular Reflection */}
    <path d="M 54 74 Q 100 58 146 74 Q 120 68 80 68 Q 62 70 54 74 Z" fill="rgba(255,255,255,0.2)" />

    {/* Eyes */}
    {!eyesClosed && (
      <>
        <circle cx="78" cy="95" r="13" fill="url(#eye-glow)" />
        <circle cx="78" cy="95" r="5" fill="#fff" />
        
        <circle cx="122" cy="95" r="13" fill="url(#eye-glow)" />
        <circle cx="122" cy="95" r="5" fill="#fff" />
      </>
    )}

    {/* Neck */}
    <path d="M 85 140 L 115 140 L 110 152 L 90 152 Z" fill="url(#dark-joint)" />

    {/* Torso */}
    <path d="M 75 145 Q 100 140 125 145 Q 140 185 100 195 Q 60 185 75 145 Z" fill="url(#white-gloss)" />
    <circle cx="115" cy="165" r="2.5" fill="rgba(43, 103, 119, 0.4)" />

    {/* Legs */}
    {/* Left Leg */}
    <circle cx="80" cy="190" r="12" fill="url(#dark-joint)" />
    <line x1="80" y1="190" x2="75" y2="220" stroke="url(#white-gloss)" strokeWidth="18" strokeLinecap="round" />
    <path d="M 62 220 Q 75 210 88 220 Q 88 232 75 232 Q 62 232 62 220 Z" fill="url(#white-gloss)" />
    <path d="M 64 228 L 86 228 L 82 235 L 68 235 Z" fill="url(#dark-joint)" />

    {/* Right Leg */}
    <circle cx="120" cy="190" r="12" fill="url(#dark-joint)" />
    <line x1="120" y1="190" x2="125" y2="220" stroke="url(#white-gloss)" strokeWidth="18" strokeLinecap="round" />
    <path d="M 112 220 Q 125 210 138 220 Q 138 232 125 232 Q 112 232 112 220 Z" fill="url(#white-gloss)" />
    <path d="M 114 228 L 136 228 L 132 235 L 118 235 Z" fill="url(#dark-joint)" />

    {/* Arms */}
    {/* Left Arm */}
    <g style={{ 
      transformOrigin: "55px 155px", 
      transition: "transform 0.4s cubic-bezier(0.4, 0, 0.2, 1)", 
      transform: eyesClosed ? "translate(-8px, -15px) rotate(-160deg)" : "rotate(0deg)" 
    }}>
      <circle cx="55" cy="155" r="14" fill="url(#dark-joint)" />
      <path d="M 45 155 A 14 14 0 0 1 65 155 Z" fill="url(#white-gloss)" />
      <path d="M 50 160 L 40 185 A 8 8 0 0 0 55 190 L 60 160 Z" fill="url(#white-gloss)" />
      <circle cx="45" cy="190" r="8" fill="url(#dark-joint)" />
      <path d="M 40 190 L 35 210 A 5 5 0 0 0 45 210 L 50 190 Z" fill="url(#white-gloss)" />
      
      {/* Cute Natural Human-like Glove */}
      <circle cx="42" cy="215" r="10" fill="url(#white-gloss)" />
      {/* Thumb */}
      <line x1="48" y1="210" x2="52" y2="200" stroke="url(#white-gloss)" strokeWidth="7" strokeLinecap="round" />
      {/* Fingers */}
      <line x1="36" y1="212" x2="33" y2="225" stroke="url(#white-gloss)" strokeWidth="7.5" strokeLinecap="round" />
      <line x1="42" y1="215" x2="40" y2="230" stroke="url(#white-gloss)" strokeWidth="7.5" strokeLinecap="round" />
      <line x1="48" y1="215" x2="47" y2="228" stroke="url(#white-gloss)" strokeWidth="7.5" strokeLinecap="round" />
    </g>

    {/* Right Arm */}
    <g style={{ 
      transformOrigin: "145px 155px", 
      transition: "transform 0.4s cubic-bezier(0.4, 0, 0.2, 1)", 
      transform: eyesClosed ? "translate(8px, -15px) rotate(160deg)" : "rotate(0deg)" 
    }}>
      <circle cx="145" cy="155" r="14" fill="url(#dark-joint)" />
      <path d="M 135 155 A 14 14 0 0 1 155 155 Z" fill="url(#white-gloss)" />
      <path d="M 150 160 L 160 185 A 8 8 0 0 0 145 190 L 140 160 Z" fill="url(#white-gloss)" />
      <circle cx="155" cy="190" r="8" fill="url(#dark-joint)" />
      <path d="M 160 190 L 165 210 A 5 5 0 0 0 155 210 L 150 190 Z" fill="url(#white-gloss)" />
      
      {/* Cute Natural Human-like Glove */}
      <circle cx="158" cy="215" r="10" fill="url(#white-gloss)" />
      {/* Thumb */}
      <line x1="152" y1="210" x2="148" y2="200" stroke="url(#white-gloss)" strokeWidth="7" strokeLinecap="round" />
      {/* Fingers */}
      <line x1="164" y1="212" x2="167" y2="225" stroke="url(#white-gloss)" strokeWidth="7.5" strokeLinecap="round" />
      <line x1="158" y1="215" x2="160" y2="230" stroke="url(#white-gloss)" strokeWidth="7.5" strokeLinecap="round" />
      <line x1="152" y1="215" x2="153" y2="228" stroke="url(#white-gloss)" strokeWidth="7.5" strokeLinecap="round" />
    </g>
  </svg>
);


// ── Window Hook ─────────────────────────────────────────────────────────────
const useWindowSize = () => {
  const [size, setSize] = useState({ width: window.innerWidth || 1200, height: window.innerHeight || 800 });
  useEffect(() => {
    const handleResize = () => setSize({ width: window.innerWidth, height: window.innerHeight });
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, []);
  return size;
};

// Generates smooth elegant bezier curve
const createCurve = (x1, y1, x2, y2) => {
  const midX = x1 + (x2 - x1) * 0.5;
  const midY = y1 + (y2 - y1) * 0.1;
  return `M ${x1} ${y1} C ${midX} ${y1}, ${midX} ${y2}, ${x2} ${y2}`;
};

// ── Network Background ──────────────────────────────────────────────────────
const NetworkBackground = ({ botMsg, eyesClosed }) => {
  const { width, height } = useWindowSize();
  const cx = width / 2;
  const cy = height / 2;

  // Track mouse for parallax effect
  const [mousePos, setMousePos] = useState({ x: 0, y: 0 });
  const [time, setTime] = useState(0);

  useEffect(() => {
    const handleMouseMove = (e) => {
      // Normalize to -1 .. 1
      const x = (e.clientX / width) * 2 - 1;
      const y = (e.clientY / height) * 2 - 1;
      setMousePos({ x, y });
    };
    window.addEventListener("mousemove", handleMouseMove);
    return () => window.removeEventListener("mousemove", handleMouseMove);
  }, [width, height]);

  // Continuous floating animation loop
  useEffect(() => {
    let animationFrameId;
    const start = Date.now();
    const renderLoop = () => {
      setTime(Date.now() - start);
      animationFrameId = requestAnimationFrame(renderLoop);
    };
    renderLoop();
    return () => cancelAnimationFrame(animationFrameId);
  }, []);

  // Layout inspired perfectly by the image with the specific requested items
  const nodes = [
    // Left side
    { id: 1, x: 0.18, y: 0.22, element: <TodoCard />, color: "#a6c8df", pFactor: 20 },
    { id: 2, x: 0.2, y: 0.5, element: <FolderPremium color="#7eb2d9" badge="Res" />, color: "#2b6777", pFactor: -15 },
    { id: 3, x: 0.15, y: 0.75, element: <DocumentPremium type="PDF" color="#2b6777" />, color: "#d9e8f5", pFactor: 30 },
    { id: 4, x: 0.3, y: 0.65, element: <StickyNote />, color: "#52ab98", pFactor: 10 },
    
    // Right side
    { id: 5, x: 0.8, y: 0.2, element: <FolderPremium color="#52ab98" />, color: "#7eb2d9", pFactor: 25 },
    { id: 6, x: 0.85, y: 0.45, element: <DocumentPremium type="TXT" color="#555" />, color: "#f2f2f2", pFactor: -20 },
    { id: 7, x: 0.78, y: 0.7, element: <FolderPremium color="#a6c8df" badge="Files" />, color: "#a6c8df", pFactor: 15 },
    { id: 8, x: 0.88, y: 0.8, element: <DocumentPremium type="DOC" color="#2b6777" />, color: "#52ab98", pFactor: -10 },
  ];

  return (
    <div className="auth-network-bg">
      <svg width="100%" height="100%" style={{ position: "absolute", inset: 0, overflow: "visible" }}>
        <defs>
          {nodes.map(n => (
            <linearGradient key={`grad-${n.id}`} id={`grad-${n.id}`} x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#fff" stopOpacity="0.8" />
              <stop offset="100%" stopColor={n.color} stopOpacity="0.2" />
            </linearGradient>
          ))}
        </defs>
        {nodes.map(n => {
          const nx = n.x * width;
          const ny = n.y * height;
          
          // Continuous oscillation + Mouse parallax
          const oscX = Math.sin(time / 1500 + n.id) * 15;
          const oscY = Math.cos(time / 2000 + n.id) * 15;

          // Apply line parallax slightly less than node parallax
          const px = nx + mousePos.x * (n.pFactor * 0.5) + oscX;
          const py = ny + mousePos.y * (n.pFactor * 0.5) + oscY;

          return (
            <path
              key={`path-${n.id}`}
              d={createCurve(cx, cy, px, py)}
              className="network-path-premium"
              stroke={`url(#grad-${n.id})`}
            />
          );
        })}
      </svg>
      {nodes.map(n => {
        // Continuous oscillation + Node parallax
        const oscX = Math.sin(time / 1500 + n.id) * 15;
        const oscY = Math.cos(time / 2000 + n.id) * 15;
        const tx = mousePos.x * n.pFactor + oscX;
        const ty = mousePos.y * n.pFactor + oscY;
        
        return (
          <div 
            key={`node-${n.id}`} 
            className="network-node-premium" 
            style={{ 
              left: `${n.x * 100}%`, 
              top: `${n.y * 100}%`,
              transform: `translate(calc(-50% + ${tx}px), calc(-50% + ${ty}px))`
            }}
          >
            {n.element}
          </div>
        )
      })}

      {/* Chatbot Helper standing at bottom-left */}
      <div className="chatbot-helper-premium">
        <div className="cloud-bubble" key={botMsg}>{botMsg}</div>
        <RobotCharacter eyesClosed={eyesClosed} />
      </div>
    </div>
  );
};


function Auth() {
  const [mode, setMode] = useState("login"); // "login" | "register"
  const [form, setForm] = useState({ username: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  
  // Forgot Password States
  const [showFpModal, setShowFpModal] = useState(false);
  const [fpStep, setFpStep] = useState(1);
  const [fpEmail, setFpEmail] = useState("");
  const [fpOtp, setFpOtp] = useState("");
  const [fpNewPass, setFpNewPass] = useState("");
  const [fpLoading, setFpLoading] = useState(false);
  const [fpMsg, setFpMsg] = useState({ type: "", text: "" });
  const [fpOtpCountdown, setFpOtpCountdown] = useState(0);

  useEffect(() => {
    if (fpOtpCountdown <= 0) return;
    const timer = setTimeout(() => {
      setFpOtpCountdown(fpOtpCountdown - 1);
    }, 1000);
    return () => clearTimeout(timer);
  }, [fpOtpCountdown]);
  
  // Bot States
  const [focusedField, setFocusedField] = useState(null);
  const [hoveredField, setHoveredField] = useState(null);

  // Deriving strictly from focus state makes the eye behavior absolutely stable
  const eyesClosed = focusedField === "password";

  let botMsg = "Welcome to your intelligent workspace.";
  if (focusedField === "password") {
    botMsg = "Privacy mode enabled. Your password is secure.";
  } else if (hoveredField === "google") {
    botMsg = "Continue seamlessly with your Google account.";
  } else if (hoveredField === "github") {
    botMsg = "Authenticate via your GitHub profile.";
  } else if (hoveredField === "toggle") {
    botMsg = "Switch between registration and login.";
  } else if (hoveredField === "submit") {
    botMsg = "Click to proceed.";
  } else if (focusedField === "email") {
    botMsg = "Please enter your email address.";
  } else if (focusedField === "username") {
    botMsg = "Please provide a username for your account.";
  } else if (loading) {
    botMsg = "Authenticating your credentials...";
  } else if (error) {
    botMsg = "Authentication failed. Please verify your details.";
  }

  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  useEffect(() => {
    const token = searchParams.get("token");
    const username = searchParams.get("username");
    const userId = searchParams.get("user_id");

    if (token && username && userId) {
      saveAuth(token, username, userId);
      navigate("/", { replace: true });
    }
  }, [searchParams, navigate]);

  const handle = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  const submit = async () => {
    setError("");
    setLoading(true);
    try {
      if (mode === "register") {
        await api.register(form.username, form.email, form.password);
        setMode("login");
        setError("Registered! Please log in.");
      } else {
        const data = await api.login(form.email, form.password);
        saveAuth(data.access_token, data.username, data.user_id);
        navigate("/");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const oauthLogin = (provider) => {
    window.location.href = api.getOAuthUrl(provider);
  };

  const handleLeave = () => {
    // Only clear hover state, do NOT clear focus state so eyes stay closed!
    setHoveredField(null);
  };

  const handleSendFpOtp = async (e) => {
    if (e) e.preventDefault();
    if (fpOtpCountdown > 0) return;
    if (!fpEmail.trim()) return setFpMsg({ type: "error", text: "Please enter your email." });
    setFpLoading(true); setFpMsg({ type: "", text: "" });
    try {
      const res = await api.sendForgotPasswordOtp(fpEmail.trim());
      setFpStep(2);
      setFpOtpCountdown(20);
      const otpText = res.otp_simulated ? ` (Simulated OTP: ${res.otp_simulated})` : "";
      setFpMsg({ type: "success", text: `OTP sent to your email!${otpText}` });
    } catch (err) { setFpMsg({ type: "error", text: err.message || "Failed to send OTP." }); }
    finally { setFpLoading(false); }
  };

  const handleResetFp = async (e) => {
    e.preventDefault();
    if (!fpOtp.trim() || !fpNewPass.trim()) return setFpMsg({ type: "error", text: "Please fill all fields." });
    setFpLoading(true); setFpMsg({ type: "", text: "" });
    try {
      await api.resetPassword(fpEmail.trim(), fpOtp.trim(), fpNewPass);
      setFpMsg({ type: "success", text: "Password reset successfully!" });
      setTimeout(() => { setShowFpModal(false); setFpStep(1); setFpEmail(""); setFpOtp(""); setFpNewPass(""); setFpMsg({ type: "", text: "" }); }, 1500);
    } catch (err) { setFpMsg({ type: "error", text: err.message || "Failed to reset password." }); }
    finally { setFpLoading(false); }
  };

  return (
    <div className="auth-page">
      <NetworkBackground botMsg={botMsg} eyesClosed={eyesClosed} />
      <div className="auth-card" onMouseLeave={handleLeave}>
        <h1 className="auth-title">ResHub</h1>
        <p className="auth-sub">{mode === "login" ? "Welcome back!" : "Create your account"}</p>

        {mode === "register" && (
          <input
            className="auth-input"
            name="username"
            placeholder="Username"
            value={form.username}
            onChange={handle}
            onFocus={() => setFocusedField("username")}
            onBlur={() => setFocusedField(null)}
          />
        )}
        <input
          className="auth-input"
          name="email"
          type="email"
          placeholder="Email"
          value={form.email}
          onChange={handle}
          onFocus={() => setFocusedField("email")}
          onBlur={() => setFocusedField(null)}
        />
        <input
          className="auth-input"
          name="password"
          type="password"
          placeholder="Password"
          value={form.password}
          onChange={handle}
          onKeyDown={(e) => e.key === "Enter" && submit()}
          onFocus={() => setFocusedField("password")}
          onBlur={() => setFocusedField(null)}
        />

        {mode === "login" && (
          <div style={{ width: '100%', textAlign: 'right', marginTop: '-4px', marginBottom: '8px' }}>
            <span onClick={() => setShowFpModal(true)} style={{ color: '#2b6777', fontSize: '13px', cursor: 'pointer', fontWeight: 500 }}>Forgot Password?</span>
          </div>
        )}

        {error && <p className="auth-error">{error}</p>}

        <button 
          className="auth-btn" 
          onClick={submit} 
          disabled={loading} 
          onMouseEnter={() => setHoveredField("submit")}
          onMouseLeave={() => setHoveredField(null)}
        >
          {loading ? "Please wait..." : mode === "login" ? "Log In" : "Register"}
        </button>

        <div className="auth-divider">
          <span>or</span>
        </div>

        <button 
          className="auth-oauth-btn auth-oauth-google" 
          onClick={() => oauthLogin("google")}
          onMouseEnter={() => setHoveredField("google")}
          onMouseLeave={() => setHoveredField(null)}
        >
          <svg className="auth-oauth-icon" viewBox="0 0 24 24">
            <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 01-2.2 3.32v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.1z" fill="#4285F4"/>
            <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853"/>
            <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" fill="#FBBC05"/>
            <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335"/>
          </svg>
          Continue with Google
        </button>

        <button 
          className="auth-oauth-btn auth-oauth-github" 
          onClick={() => oauthLogin("github")}
          onMouseEnter={() => setHoveredField("github")}
          onMouseLeave={() => setHoveredField(null)}
        >
          <svg className="auth-oauth-icon" viewBox="0 0 24 24" fill="currentColor">
            <path d="M12 0C5.37 0 0 5.37 0 12c0 5.31 3.435 9.795 8.205 11.385.6.105.825-.255.825-.57 0-.285-.015-1.23-.015-2.235-3.015.555-3.795-.735-4.035-1.41-.135-.345-.72-1.41-1.23-1.695-.42-.225-1.02-.78-.015-.795.945-.015 1.62.87 1.845 1.23 1.08 1.815 2.805 1.305 3.495.99.105-.78.42-1.305.765-1.605-2.67-.3-5.46-1.335-5.46-5.925 0-1.305.465-2.385 1.23-3.225-.12-.3-.54-1.53.12-3.18 0 0 1.005-.315 3.3 1.23.96-.27 1.98-.405 3-.405s2.04.135 3 .405c2.295-1.56 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18.765.84 1.23 1.905 1.23 3.225 0 4.605-2.805 5.625-5.475 5.925.435.375.81 1.095.81 2.22 0 1.605-.015 2.895-.015 3.3 0 .315.225.69.825.57A12.02 12.02 0 0024 12c0-6.63-5.37-12-12-12z"/>
          </svg>
          Continue with GitHub
        </button>

        <p 
          className="auth-toggle" 
          onMouseEnter={() => setHoveredField("toggle")}
          onMouseLeave={() => setHoveredField(null)}
        >
          {mode === "login" ? "Don't have an account? " : "Already have an account? "}
          <span onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }}>
            {mode === "login" ? "Register" : "Log in"}
          </span>
        </p>
      </div>

      {showFpModal && (
        <div className="modal-backdrop" onClick={() => setShowFpModal(false)}>
          <div className="modal-box" onClick={(e) => e.stopPropagation()} style={{ width: '400px', padding: '30px', textAlign: 'center' }}>
            <div className="modal-header">
              <h3 style={{ margin: 0, color: '#2b6777' }}>Forgot Password</h3>
              <button className="modal-close" onClick={() => setShowFpModal(false)}>✕</button>
            </div>
            <p style={{ fontSize: 14, color: '#666', marginTop: 10, marginBottom: 20 }}>
              {fpStep === 1 ? "Enter your email to receive an OTP." : "Enter the OTP and your new password."}
            </p>

            {fpMsg.text && (
              <p style={{
                padding: "10px", 
                borderRadius: "5px", 
                backgroundColor: fpMsg.type === "error" ? "#fdecea" : "#e9f7ef",
                color: fpMsg.type === "error" ? "#c0392b" : "#1a5c2e",
                fontSize: "14px",
                marginBottom: "20px"
              }}>
                {fpMsg.text}
              </p>
            )}

            {fpStep === 1 ? (
              <form onSubmit={handleSendFpOtp} style={{ display: 'flex', flexDirection: 'column', gap: 15 }}>
                <input
                  style={{ padding: '12px', borderRadius: '8px', border: '1px solid #ccc' }}
                  type="email"
                  placeholder="Email Address"
                  value={fpEmail}
                  onChange={(e) => setFpEmail(e.target.value)}
                  disabled={fpLoading}
                  autoFocus
                />
                <button type="submit" disabled={fpLoading || fpOtpCountdown > 0} style={{ padding: '12px', borderRadius: '8px', background: fpOtpCountdown > 0 ? '#a0b6bb' : '#3b8a9f', color: '#fff', border: 'none', fontWeight: 'bold', cursor: fpOtpCountdown > 0 ? 'not-allowed' : 'pointer' }}>
                  {fpLoading ? "Sending..." : fpOtpCountdown > 0 ? `Resend OTP (${fpOtpCountdown}s)` : "Send OTP"}
                </button>
              </form>
            ) : (
              <form onSubmit={handleResetFp} style={{ display: 'flex', flexDirection: 'column', gap: 15 }}>
                <input
                  style={{ padding: '12px', borderRadius: '8px', border: '1px solid #ccc', background: '#f5f5f5' }}
                  type="email"
                  value={fpEmail}
                  disabled
                />
                <div style={{ display: 'flex', flexDirection: 'column', gap: 5 }}>
                  <input
                    style={{ padding: '12px', borderRadius: '8px', border: '1px solid #ccc' }}
                    type="text"
                    placeholder="Enter OTP"
                    value={fpOtp}
                    onChange={(e) => setFpOtp(e.target.value)}
                    disabled={fpLoading}
                    autoFocus
                  />
                  <div style={{ textAlign: 'right', fontSize: '12px', marginTop: '2px' }}>
                    {fpOtpCountdown > 0 ? (
                      <span style={{ color: '#888' }}>Resend OTP in {fpOtpCountdown}s</span>
                    ) : (
                      <span 
                        onClick={() => handleSendFpOtp(null)} 
                        style={{ color: '#2b6777', cursor: 'pointer', fontWeight: 600, textDecoration: 'underline' }}
                      >
                        Resend OTP
                      </span>
                    )}
                  </div>
                </div>
                <input
                  style={{ padding: '12px', borderRadius: '8px', border: '1px solid #ccc' }}
                  type="password"
                  placeholder="New Password"
                  value={fpNewPass}
                  onChange={(e) => setFpNewPass(e.target.value)}
                  disabled={fpLoading}
                />
                <button type="submit" disabled={fpLoading} style={{ padding: '12px', borderRadius: '8px', background: '#509db0', color: '#fff', border: 'none', fontWeight: 'bold', cursor: 'pointer' }}>
                  {fpLoading ? "Resetting..." : "Reset Password"}
                </button>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default Auth;
