import { useState, useEffect, useRef } from "react";
import * as THREE from "three";
import { useNavigate, useSearchParams, Link } from "react-router-dom";
import { api } from "./api";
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

const RobotCharacter = ({ eyesClosed }) => {
  const mountRef = useRef(null);
  
  useEffect(() => {
    if (!mountRef.current) return;
    
    // Scene setup
    const scene = new THREE.Scene();
    
    // Camera
    const camera = new THREE.PerspectiveCamera(45, 180 / 216, 0.1, 1000);
    camera.position.z = 8;
    camera.position.y = 1;
    
    // Renderer
    const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    renderer.setSize(180, 216);
    renderer.setPixelRatio(window.devicePixelRatio);
    mountRef.current.appendChild(renderer.domElement);
    
    // Group for the whole robot
    const robotGroup = new THREE.Group();
    scene.add(robotGroup);

    // Materials
    const metalMat = new THREE.MeshStandardMaterial({
      color: 0xe2e8f0,
      metalness: 0.7,
      roughness: 0.2,
    });
    
    const darkMetalMat = new THREE.MeshStandardMaterial({
      color: 0x334155,
      metalness: 0.8,
      roughness: 0.5,
    });
    
    const eyeMat = new THREE.MeshStandardMaterial({
      color: 0x00f0ff,
      emissive: 0x00f0ff,
      emissiveIntensity: 1.5,
    });
    
    const lightMat = new THREE.MeshStandardMaterial({
      color: 0xfde047,
      emissive: 0xfde047,
      emissiveIntensity: 1,
    });

    // Body
    const bodyGeo = new THREE.CylinderGeometry(0.8, 0.7, 1.2, 32);
    const body = new THREE.Mesh(bodyGeo, metalMat);
    body.position.y = -0.5;
    robotGroup.add(body);

    // Neck
    const neckGeo = new THREE.CylinderGeometry(0.3, 0.3, 0.4, 16);
    const neck = new THREE.Mesh(neckGeo, darkMetalMat);
    neck.position.y = 0.2;
    robotGroup.add(neck);

    // Head Group (so it can rotate independently)
    const headGroup = new THREE.Group();
    headGroup.position.y = 0.9;
    robotGroup.add(headGroup);

    // Head shape
    const headGeo = new THREE.BoxGeometry(1.4, 1, 1.2);
    const head = new THREE.Mesh(headGeo, metalMat);
    headGroup.add(head);
    
    // Face plate (dark area for eyes)
    const faceGeo = new THREE.BoxGeometry(1.2, 0.6, 1.25);
    const face = new THREE.Mesh(faceGeo, darkMetalMat);
    face.position.z = 0.01;
    headGroup.add(face);

    // Eyes
    const eyeGeo = new THREE.CylinderGeometry(0.15, 0.15, 1.3, 16);
    
    const leftEye = new THREE.Mesh(eyeGeo, eyeMat);
    leftEye.rotation.x = Math.PI / 2;
    leftEye.position.set(-0.3, 0, 0.05);
    headGroup.add(leftEye);
    
    const rightEye = new THREE.Mesh(eyeGeo, eyeMat);
    rightEye.rotation.x = Math.PI / 2;
    rightEye.position.set(0.3, 0, 0.05);
    headGroup.add(rightEye);

    // Antenna
    const antBaseGeo = new THREE.CylinderGeometry(0.1, 0.1, 0.3, 16);
    const antBase = new THREE.Mesh(antBaseGeo, darkMetalMat);
    antBase.position.y = 0.65;
    headGroup.add(antBase);
    
    const antStemGeo = new THREE.CylinderGeometry(0.03, 0.03, 0.5, 8);
    const antStem = new THREE.Mesh(antStemGeo, metalMat);
    antStem.position.y = 0.9;
    headGroup.add(antStem);
    
    const antTipGeo = new THREE.SphereGeometry(0.12, 16, 16);
    const antTip = new THREE.Mesh(antTipGeo, lightMat);
    antTip.position.y = 1.15;
    headGroup.add(antTip);

    // Arms Group (left and right)
    const leftArmGroup = new THREE.Group();
    leftArmGroup.position.set(-1.1, -0.2, 0);
    robotGroup.add(leftArmGroup);
    
    const rightArmGroup = new THREE.Group();
    rightArmGroup.position.set(1.1, -0.2, 0);
    robotGroup.add(rightArmGroup);

    // Shoulders
    const shoulderGeo = new THREE.SphereGeometry(0.3, 16, 16);
    const leftShoulder = new THREE.Mesh(shoulderGeo, darkMetalMat);
    leftArmGroup.add(leftShoulder);
    const rightShoulder = new THREE.Mesh(shoulderGeo, darkMetalMat);
    rightArmGroup.add(rightShoulder);

    // Upper Arms
    const upperArmGeo = new THREE.CapsuleGeometry(0.15, 0.6, 8, 16);
    const leftUpperArm = new THREE.Mesh(upperArmGeo, metalMat);
    leftUpperArm.position.y = -0.4;
    leftArmGroup.add(leftUpperArm);
    
    const rightUpperArm = new THREE.Mesh(upperArmGeo, metalMat);
    rightUpperArm.position.y = -0.4;
    rightArmGroup.add(rightUpperArm);

    // Hands (Claws)
    const clawGeo = new THREE.TorusGeometry(0.18, 0.08, 8, 16, Math.PI * 1.5);
    
    const leftClaw = new THREE.Mesh(clawGeo, darkMetalMat);
    leftClaw.rotation.x = Math.PI;
    leftClaw.position.y = -0.9;
    leftArmGroup.add(leftClaw);
    
    const rightClaw = new THREE.Mesh(clawGeo, darkMetalMat);
    rightClaw.rotation.x = Math.PI;
    rightClaw.position.y = -0.9;
    rightArmGroup.add(rightClaw);
    
    // Lighting
    const ambientLight = new THREE.AmbientLight(0xffffff, 0.7);
    scene.add(ambientLight);
    
    const pointLight = new THREE.PointLight(0xffffff, 2, 20);
    pointLight.position.set(5, 5, 5);
    scene.add(pointLight);
    
    const fillLight = new THREE.PointLight(0x88ccff, 1, 20);
    fillLight.position.set(-5, 0, 2);
    scene.add(fillLight);
    
    // Animation loop
    let animationFrameId;
    let time = 0;
    
    const renderLoop = () => {
      time += 0.03; // Slightly faster time for this robot
      
      // Hover animation
      robotGroup.position.y = Math.sin(time) * 0.15;
      
      // Idle head look around
      const headTargetX = Math.sin(time * 0.5) * 0.2;
      const headTargetY = Math.sin(time * 0.3) * 0.3;
      
      // React to 'eyesClosed' (typing password)
      if (eyesClosed) {
        // Privacy mode: 
        // 1. Head looks straight down
        headGroup.rotation.x = THREE.MathUtils.lerp(headGroup.rotation.x, 0.5, 0.1);
        headGroup.rotation.y = THREE.MathUtils.lerp(headGroup.rotation.y, 0, 0.1);
        
        // 2. Arms raise up to cover eyes
        leftArmGroup.rotation.z = THREE.MathUtils.lerp(leftArmGroup.rotation.z, -2.5, 0.1);
        leftArmGroup.rotation.x = THREE.MathUtils.lerp(leftArmGroup.rotation.x, -0.5, 0.1);
        
        rightArmGroup.rotation.z = THREE.MathUtils.lerp(rightArmGroup.rotation.z, 2.5, 0.1);
        rightArmGroup.rotation.x = THREE.MathUtils.lerp(rightArmGroup.rotation.x, -0.5, 0.1);
        
        // 3. Eyes turn off (squint/scale down) and antenna blinks red
        leftEye.scale.y = THREE.MathUtils.lerp(leftEye.scale.y, 0.1, 0.2);
        rightEye.scale.y = THREE.MathUtils.lerp(rightEye.scale.y, 0.1, 0.2);
        leftEye.scale.x = THREE.MathUtils.lerp(leftEye.scale.x, 0.7, 0.2);
        rightEye.scale.x = THREE.MathUtils.lerp(rightEye.scale.x, 0.7, 0.2);
        
        eyeMat.color.lerp(new THREE.Color(0x64748b), 0.1);
        eyeMat.emissive.lerp(new THREE.Color(0x334155), 0.1);
        
        // Blinking red antenna
        const blink = Math.sin(time * 5) > 0 ? 1 : 0.2;
        lightMat.color.setHex(0xef4444);
        lightMat.emissive.setHex(0xef4444);
        lightMat.emissiveIntensity = blink;
        
      } else {
        // Active mode:
        // 1. Head looks around
        headGroup.rotation.x = THREE.MathUtils.lerp(headGroup.rotation.x, headTargetX, 0.05);
        headGroup.rotation.y = THREE.MathUtils.lerp(headGroup.rotation.y, headTargetY, 0.05);
        
        // 2. Arms swing slightly
        const armSwing = Math.sin(time) * 0.1;
        leftArmGroup.rotation.z = THREE.MathUtils.lerp(leftArmGroup.rotation.z, 0.2, 0.1);
        leftArmGroup.rotation.x = THREE.MathUtils.lerp(leftArmGroup.rotation.x, armSwing, 0.1);
        
        rightArmGroup.rotation.z = THREE.MathUtils.lerp(rightArmGroup.rotation.z, -0.2, 0.1);
        rightArmGroup.rotation.x = THREE.MathUtils.lerp(rightArmGroup.rotation.x, -armSwing, 0.1);
        
        // 3. Eyes open wide, antenna glows steady yellow/cyan
        leftEye.scale.y = THREE.MathUtils.lerp(leftEye.scale.y, 1, 0.2);
        rightEye.scale.y = THREE.MathUtils.lerp(rightEye.scale.y, 1, 0.2);
        leftEye.scale.x = THREE.MathUtils.lerp(leftEye.scale.x, 1, 0.2);
        rightEye.scale.x = THREE.MathUtils.lerp(rightEye.scale.x, 1, 0.2);
        
        eyeMat.color.lerp(new THREE.Color(0x00f0ff), 0.1);
        eyeMat.emissive.lerp(new THREE.Color(0x00f0ff), 0.1);
        
        lightMat.color.setHex(0xfde047);
        lightMat.emissive.setHex(0xfde047);
        lightMat.emissiveIntensity = 1;
      }
      
      renderer.render(scene, camera);
      animationFrameId = requestAnimationFrame(renderLoop);
    };
    
    renderLoop();
    
    // Cleanup
    return () => {
      cancelAnimationFrame(animationFrameId);
      if (mountRef.current && renderer.domElement) {
        mountRef.current.removeChild(renderer.domElement);
      }
      // dispose geometries and materials
      [bodyGeo, neckGeo, headGeo, faceGeo, eyeGeo, antBaseGeo, antStemGeo, antTipGeo, shoulderGeo, upperArmGeo, clawGeo].forEach(g => g.dispose());
      [metalMat, darkMetalMat, eyeMat, lightMat].forEach(m => m.dispose());
      renderer.dispose();
    };
  }, [eyesClosed]);

  return <div ref={mountRef} style={{ width: 180, height: 216, filter: 'drop-shadow(0 15px 30px rgba(0, 0, 0, 0.15))', transition: 'filter 0.3s ease' }} />;
};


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
  const [fpEmail, setFpEmail] = useState("");
  const [fpLoading, setFpLoading] = useState(false);
  const [fpMsg, setFpMsg] = useState({ type: "", text: "" });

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

  const handle = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  const submit = async () => {
    setError("");
    setLoading(true);
    try {
      const { auth } = await import("./firebase");
      const { createUserWithEmailAndPassword, signInWithEmailAndPassword, updateProfile } = await import("firebase/auth");
      
      if (mode === "register") {
        const userCred = await createUserWithEmailAndPassword(auth, form.email, form.password);
        if (form.username) {
          await updateProfile(userCred.user, { displayName: form.username });
        }
        // Force token fetch so backend auto-syncs user profile
        await userCred.user.getIdToken(true);
        await api.getProfile(); // Trigger backend auto-sync
        navigate("/");
      } else {
        const userCred = await signInWithEmailAndPassword(auth, form.email, form.password);
        await userCred.user.getIdToken(true);
        navigate("/");
      }
    } catch (err) {
      setError(err.message.replace("Firebase: ", ""));
    } finally {
      setLoading(false);
    }
  };

  const oauthLogin = async (providerName) => {
    try {
      const { auth } = await import("./firebase");
      const { signInWithPopup, GoogleAuthProvider, GithubAuthProvider } = await import("firebase/auth");
      
      const provider = providerName === "google" ? new GoogleAuthProvider() : new GithubAuthProvider();
      const userCred = await signInWithPopup(auth, provider);
      await userCred.user.getIdToken(true);
      await api.getProfile(); // Trigger backend auto-sync
      navigate("/");
    } catch (err) {
      setError(err.message.replace("Firebase: ", ""));
    }
  };

  const handleLeave = () => {
    setHoveredField(null);
  };

  const handleSendFpEmail = async (e) => {
    e.preventDefault();
    if (!fpEmail.trim()) return setFpMsg({ type: "error", text: "Please enter your email." });
    setFpLoading(true); setFpMsg({ type: "", text: "" });
    try {
      const { auth } = await import("./firebase");
      const { sendPasswordResetEmail } = await import("firebase/auth");
      await sendPasswordResetEmail(auth, fpEmail.trim());
      setFpMsg({ type: "success", text: `Reset email sent! Check your inbox.` });
      setTimeout(() => { setShowFpModal(false); setFpEmail(""); setFpMsg({ type: "", text: "" }); }, 3000);
    } catch (err) { 
      setFpMsg({ type: "error", text: err.message.replace("Firebase: ", "") }); 
    } finally { 
      setFpLoading(false); 
    }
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
              Enter your email address and we will send you a password reset link.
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

            <form onSubmit={handleSendFpEmail} style={{ display: 'flex', flexDirection: 'column', gap: 15 }}>
              <input
                style={{ padding: '12px', borderRadius: '8px', border: '1px solid #ccc' }}
                type="email"
                placeholder="Email Address"
                value={fpEmail}
                onChange={(e) => setFpEmail(e.target.value)}
                disabled={fpLoading}
                autoFocus
              />
              <button type="submit" disabled={fpLoading} style={{ padding: '12px', borderRadius: '8px', background: '#3b8a9f', color: '#fff', border: 'none', fontWeight: 'bold', cursor: 'pointer' }}>
                {fpLoading ? "Sending..." : "Send Reset Email"}
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default Auth;
