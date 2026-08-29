import React, { useEffect, useRef } from 'react';
import { motion, useScroll, useTransform } from 'framer-motion';
import { useNavigate } from 'react-router-dom';
import * as THREE from 'three';
import './presentation.css';

// A helper component to fade text based on scroll position
const ScrollSection = ({ children, scrollYProgress, index, totalSections }) => {
  // Each section occupies a fraction of the total scroll
  const sectionStart = index / totalSections;
  const sectionPeak = (index + 0.5) / totalSections;
  const sectionEnd = (index + 1) / totalSections;

  // Opacity: fade in leading up to peak, fade out after
  const opacity = useTransform(
    scrollYProgress,
    [sectionStart, sectionPeak - 0.05, sectionPeak + 0.05, sectionEnd],
    [0, 1, 1, 0]
  );
  
  // Y position: float up slightly as it comes into view
  const y = useTransform(
    scrollYProgress,
    [sectionStart, sectionPeak],
    [50, 0]
  );

  // Scale: slight zoom effect
  const scale = useTransform(
    scrollYProgress,
    [sectionStart, sectionPeak, sectionEnd],
    [0.9, 1, 1.1]
  );

  return (
    <div className="pres-section">
      <motion.div style={{ opacity, y, scale }} className="pres-content-box">
        {children}
      </motion.div>
    </div>
  );
};

export default function Presentation() {
  const canvasRef = useRef(null);
  const navigate = useNavigate();
  const { scrollYProgress } = useScroll(); // tracks 0 to 1 over the whole page

  const totalSections = 7;

  useEffect(() => {
    if (!canvasRef.current) return;
    const container = canvasRef.current;

    // --- THREE.JS SETUP ---
    const scene = new THREE.Scene();
    scene.fog = new THREE.FogExp2(0x020617, 0.03);

    const camera = new THREE.PerspectiveCamera(75, window.innerWidth / window.innerHeight, 0.1, 1000);
    // Initial camera position
    camera.position.set(0, 0, 50);

    const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    container.appendChild(renderer.domElement);

    // --- SCENE OBJECTS ---
    const objectsGroup = new THREE.Group();
    scene.add(objectsGroup);

    // 1. Chaotic Red Nodes (Section 1: Problem)
    const redMat = new THREE.MeshStandardMaterial({
      color: 0xef4444,
      emissive: 0xef4444,
      emissiveIntensity: 0.5,
      roughness: 0.2,
      metalness: 0.8
    });
    for(let i=0; i<30; i++) {
      const mesh = new THREE.Mesh(new THREE.TetrahedronGeometry(1.5), redMat);
      mesh.position.set(
        (Math.random() - 0.5) * 40,
        (Math.random() - 0.5) * 40,
        Math.random() * 40 // z between 0 and 40 (closest to camera start)
      );
      mesh.rotation.set(Math.random()*Math.PI, Math.random()*Math.PI, 0);
      objectsGroup.add(mesh);
    }

    // 2. Organized Blue Cubes (Section 2: Solution & Features)
    const blueMat = new THREE.MeshStandardMaterial({
      color: 0x00f0ff,
      emissive: 0x00f0ff,
      emissiveIntensity: 0.6,
      transparent: true,
      opacity: 0.8,
      roughness: 0.1,
      metalness: 0.9
    });
    for(let i=0; i<40; i++) {
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(2, 2, 2), blueMat);
      // Positioned further down the Z axis
      mesh.position.set(
        (Math.random() - 0.5) * 30,
        (Math.random() - 0.5) * 30,
        -50 - Math.random() * 50
      );
      objectsGroup.add(mesh);
    }

    // 3. Central Glowing Core (Section 3: LangGraph Architecture)
    const coreMat = new THREE.MeshStandardMaterial({
      color: 0x9333ea,
      emissive: 0x9333ea,
      emissiveIntensity: 1.5,
      wireframe: true
    });
    const coreMesh = new THREE.Mesh(new THREE.IcosahedronGeometry(8, 1), coreMat);
    coreMesh.position.set(0, 0, -150); // Deepest part of the scene
    objectsGroup.add(coreMesh);

    // Rings around the core
    const ringMat = new THREE.MeshStandardMaterial({
      color: 0x3b82f6, emissive: 0x3b82f6, emissiveIntensity: 1, side: THREE.DoubleSide
    });
    const ring1 = new THREE.Mesh(new THREE.TorusGeometry(12, 0.2, 16, 100), ringMat);
    const ring2 = new THREE.Mesh(new THREE.TorusGeometry(16, 0.2, 16, 100), ringMat);
    coreMesh.add(ring1);
    coreMesh.add(ring2);

    // Lights
    const ambientLight = new THREE.AmbientLight(0xffffff, 0.3);
    scene.add(ambientLight);
    const pointLight = new THREE.PointLight(0xffffff, 2, 200);
    pointLight.position.set(0, 0, 0);
    scene.add(pointLight);

    // --- ANIMATION & SCROLL BINDING ---
    let scrollProgress = 0;
    
    // Subscribe to framer-motion's scroll progress
    const unsubscribeScroll = scrollYProgress.on("change", (latest) => {
      scrollProgress = latest;
    });

    let animationFrameId;
    let time = 0;

    const render = () => {
      time += 0.005;

      // 1. Camera Animation based on Scroll
      // Map scroll progress (0 to 1) to camera Z position (from 60 to -120)
      const targetZ = 60 - (scrollProgress * 180);
      camera.position.z += (targetZ - camera.position.z) * 0.05; // smooth interpolation
      
      // Add slight banking/rotation to camera based on scroll
      camera.rotation.z = Math.sin(scrollProgress * Math.PI * 4) * 0.1;
      camera.position.x = Math.sin(scrollProgress * Math.PI * 2) * 5;
      camera.position.y = Math.cos(scrollProgress * Math.PI * 2) * 2;

      // 2. Continuous object animation
      coreMesh.rotation.y = time * 0.5;
      coreMesh.rotation.x = time * 0.2;
      ring1.rotation.x = Math.PI / 2 + Math.sin(time) * 0.5;
      ring1.rotation.y = time;
      ring2.rotation.x = Math.PI / 2 + Math.cos(time) * 0.5;
      ring2.rotation.y = -time * 0.8;

      // Rotate all other floating objects slowly
      objectsGroup.children.forEach((child, index) => {
        if(child !== coreMesh) {
          child.rotation.x += 0.01;
          child.rotation.y += 0.01;
          // Slowly drift them
          child.position.y += Math.sin(time + index) * 0.02;
        }
      });

      // Tie pointlight to camera
      pointLight.position.copy(camera.position);

      renderer.render(scene, camera);
      animationFrameId = requestAnimationFrame(render);
    };
    render();

    // Handle Resize
    const handleResize = () => {
      camera.aspect = window.innerWidth / window.innerHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(window.innerWidth, window.innerHeight);
    };
    window.addEventListener('resize', handleResize);

    return () => {
      unsubscribeScroll();
      cancelAnimationFrame(animationFrameId);
      window.removeEventListener('resize', handleResize);
      if (container && renderer.domElement) container.removeChild(renderer.domElement);
      // dispose materials & geometries...
      redMat.dispose(); blueMat.dispose(); coreMat.dispose(); ringMat.dispose();
      renderer.dispose();
    };
  }, []);

  return (
    <>
      <button className="pres-exit-btn" onClick={() => navigate('/')}>
        Exit Presentation ✕
      </button>

      <div className="pres-scroll-indicator">
        <span>Scroll Down</span>
        <i className="ri-arrow-down-line"></i>
      </div>

      <div ref={canvasRef} className="pres-bg-canvas" />

      {/* The scrolling container requires enough height to scroll through all sections */}
      <div className="pres-scroll-container">
        
        {/* Section 0: Title */}
        <ScrollSection scrollYProgress={scrollYProgress} index={0} totalSections={totalSections}>
          <div style={{ textAlign: 'center' }}>
            <h1 className="pres-title">ResHub</h1>
            <h2 className="pres-subtitle" style={{ color: '#00f0ff', fontSize: '2.5rem', marginBottom: '1rem' }}>
              Intelligent, Isolated Project Workspaces
            </h2>
            <p className="pres-subtitle">Presented by Dharanidharan J</p>
          </div>
        </ScrollSection>

        {/* Section 1: Problem */}
        <ScrollSection scrollYProgress={scrollYProgress} index={1} totalSections={totalSections}>
          <h2 className="pres-heading">The Problem</h2>
          <div className="pres-body">
            <p>Traditional AI tools suffer from <span className="pres-highlight">context bleeding</span> across different projects.</p>
            <ul>
              <li>Previous systems lacked isolation: conversations were global.</li>
              <li>The AI would often confuse unrelated projects, mixing up code, notes, and context.</li>
              <li>There was no unified way to scope uploaded resources, personal notes, and tasks to specific, separated workspaces.</li>
            </ul>
          </div>
        </ScrollSection>

        {/* Section 2: Solution */}
        <ScrollSection scrollYProgress={scrollYProgress} index={2} totalSections={totalSections}>
          <h2 className="pres-heading">The Solution</h2>
          <div className="pres-body">
            <p>ResHub is a <span className="pres-highlight">multi-agent ecosystem</span> completely scoped by project folders.</p>
            <ul>
              <li><strong>Hard Boundaries:</strong> Isolated resources, notes, and tasks ensure a clean context boundary per project.</li>
              <li><strong>RAG + Agentic Architecture:</strong> Eliminates confusion between projects by only injecting relevant project context.</li>
              <li><strong>Unified Interface:</strong> Chat, manage tasks, and write notes in one dynamic dashboard.</li>
            </ul>
          </div>
        </ScrollSection>

        {/* Section 3: Features */}
        <ScrollSection scrollYProgress={scrollYProgress} index={3} totalSections={totalSections}>
          <h2 className="pres-heading">Core Features</h2>
          <div className="pres-feature-grid">
            <div className="pres-feature-card">
              <h4>📁 Folders</h4>
              <p>Dedicated workspaces for complete chat and asset isolation.</p>
            </div>
            <div className="pres-feature-card">
              <h4>🧠 Resource RAG</h4>
              <p>Chat securely with uploaded documents per folder using local ChromaDB.</p>
            </div>
            <div className="pres-feature-card">
              <h4>📝 Notes & Summaries</h4>
              <p>Auto-generated document synthesis and personal markdown notes.</p>
            </div>
            <div className="pres-feature-card">
              <h4>✅ Tasks</h4>
              <p>Integrated Todo management specific to each project.</p>
            </div>
            <div className="pres-feature-card" style={{ gridColumn: "1 / -1" }}>
              <h4>🧬 Soul Memory</h4>
              <p>Long-term, hybrid-retrieval memory (BM25 + Semantic) that learns your preferences across sessions through background distillation.</p>
            </div>
          </div>
        </ScrollSection>

        {/* Section 4: Under the Hood */}
        <ScrollSection scrollYProgress={scrollYProgress} index={4} totalSections={totalSections}>
          <h2 className="pres-heading">Under the Hood</h2>
          <div className="pres-body">
            <p>ResHub is powered by a robust, open-source stack:</p>
            <ul>
              <li><span className="pres-highlight">State Machine:</span> LangGraph orchestrating specialized agents.</li>
              <li><span className="pres-highlight">Inference:</span> Groq-powered fast generation (using <code>openai/gpt-oss-20b</code>).</li>
              <li><span className="pres-highlight">Vector Store:</span> ChromaDB for fast local embeddings and semantic RAG.</li>
              <li><span className="pres-highlight">Frontend:</span> React + Vite + Three.js for dynamic UI/UX.</li>
              <li><span className="pres-highlight">Backend:</span> FastAPI with PostgreSQL and Firebase Auth.</li>
            </ul>
          </div>
        </ScrollSection>

        {/* Section 5: Architecture */}
        <ScrollSection scrollYProgress={scrollYProgress} index={5} totalSections={totalSections}>
          <h2 className="pres-heading">Agent Architecture</h2>
          <p className="pres-body">User Input + Memory Context ➔ <span className="pres-highlight">LangGraph</span> routes to:</p>
          <div className="pres-agent-grid">
            <div className="pres-agent-node">
              <div className="pres-agent-icon">🔀</div>
              <div className="pres-agent-info">
                <h3>Classifier Agent</h3>
                <p>Parses user intent and extracts required tool arguments.</p>
              </div>
            </div>
            <div className="pres-agent-node" style={{ marginLeft: "3rem" }}>
              <div className="pres-agent-icon">⚙️</div>
              <div className="pres-agent-info">
                <h3>Tool Executor Agent</h3>
                <p>Modifies the database (CRUD for folders, notes, tasks, summaries).</p>
              </div>
            </div>
            <div className="pres-agent-node" style={{ marginLeft: "3rem" }}>
              <div className="pres-agent-icon">🌐</div>
              <div className="pres-agent-info">
                <h3>Web Search Agent</h3>
                <p>DuckDuckGo fallback when local resources don't have the answer.</p>
              </div>
            </div>
            <div className="pres-agent-node" style={{ marginLeft: "3rem" }}>
              <div className="pres-agent-icon">✨</div>
              <div className="pres-agent-info">
                <h3>Generative Agent</h3>
                <p>Streams the final conversational RAG response to the UI.</p>
              </div>
            </div>
            <div className="pres-agent-node">
              <div className="pres-agent-icon">🧠</div>
              <div className="pres-agent-info">
                <h3>Memory Agent</h3>
                <p>Runs in the background, distills chats, and updates long-term "Soul" memory.</p>
              </div>
            </div>
          </div>
        </ScrollSection>

        {/* Section 6: Conclusion */}
        <ScrollSection scrollYProgress={scrollYProgress} index={6} totalSections={totalSections}>
          <div style={{ textAlign: 'center' }}>
            <h1 className="pres-title" style={{ fontSize: '6rem' }}>Thank You.</h1>
            <p className="pres-subtitle" style={{ fontSize: '2rem', marginTop: '2rem', color: '#cbd5e1' }}>
              ResHub turns messy, global AI chats into<br />organized, focused, and powerful project workspaces.
            </p>
            <p className="pres-highlight" style={{ marginTop: '4rem', fontSize: '1.8rem' }}>— Dharanidharan J</p>
          </div>
        </ScrollSection>

      </div>
    </>
  );
}
