import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useNavigate } from 'react-router-dom';
import * as THREE from 'three';
import './presentation.css';

// Slides Data extracted from the backend codebase
const slides = [
  {
    id: "title",
    content: (
      <div style={{ textAlign: 'center', marginTop: '10vh' }}>
        <h1 className="pres-title">ResHub</h1>
        <h2 className="pres-subtitle" style={{ color: '#00f0ff', fontSize: '2rem', marginBottom: '1rem' }}>
          Intelligent, Isolated Project Workspaces
        </h2>
        <p className="pres-subtitle">Presented by Dharanidharan J</p>
      </div>
    )
  },
  {
    id: "problem",
    content: (
      <>
        <h2 className="pres-heading">The Problem</h2>
        <div className="pres-body">
          <p>Traditional AI tools suffer from <span className="pres-highlight">context bleeding</span> across different projects.</p>
          <ul>
            <li>Previous systems lacked isolation: conversations were global.</li>
            <li>The AI would often confuse unrelated projects, mixing up code, notes, and context.</li>
            <li>There was no unified way to scope uploaded resources, personal notes, and tasks to specific, separated workspaces.</li>
          </ul>
        </div>
      </>
    )
  },
  {
    id: "solution",
    content: (
      <>
        <h2 className="pres-heading">The Solution</h2>
        <div className="pres-body">
          <p>ResHub is a <span className="pres-highlight">multi-agent ecosystem</span> completely scoped by project folders.</p>
          <ul>
            <li><strong>Hard Boundaries:</strong> Isolated resources, notes, and tasks ensure a clean context boundary per project.</li>
            <li><strong>RAG + Agentic Architecture:</strong> Eliminates confusion between projects by only injecting relevant project context.</li>
            <li><strong>Unified Interface:</strong> Chat, manage tasks, and write notes in one dynamic dashboard.</li>
          </ul>
        </div>
      </>
    )
  },
  {
    id: "features",
    content: (
      <>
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
      </>
    )
  },
  {
    id: "under-hood",
    content: (
      <>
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
      </>
    )
  },
  {
    id: "architecture",
    content: (
      <>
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
          <div className="pres-agent-node" style={{ marginLeft: "2rem" }}>
            <div className="pres-agent-icon">⚙️</div>
            <div className="pres-agent-info">
              <h3>Tool Executor Agent</h3>
              <p>Modifies the database (CRUD for folders, notes, tasks, summaries).</p>
            </div>
          </div>
          <div className="pres-agent-node" style={{ marginLeft: "2rem" }}>
            <div className="pres-agent-icon">🌐</div>
            <div className="pres-agent-info">
              <h3>Web Search Agent</h3>
              <p>DuckDuckGo fallback when local resources don't have the answer.</p>
            </div>
          </div>
          <div className="pres-agent-node" style={{ marginLeft: "2rem" }}>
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
      </>
    )
  },
  {
    id: "conclusion",
    content: (
      <div style={{ textAlign: 'center', marginTop: '15vh' }}>
        <h1 className="pres-title" style={{ fontSize: '4.5rem' }}>Thank You!</h1>
        <p className="pres-subtitle" style={{ fontSize: '1.8rem', marginTop: '2rem', color: '#cbd5e1' }}>
          ResHub turns messy, global AI chats into<br />organized, focused, and powerful project workspaces.
        </p>
        <p className="pres-highlight" style={{ marginTop: '3rem', fontSize: '1.5rem' }}>— Dharanidharan J</p>
      </div>
    )
  }
];

export default function Presentation() {
  const [currentSlide, setCurrentSlide] = useState(0);
  const canvasRef = useRef(null);
  const navigate = useNavigate();

  // Handle Keyboard Navigation
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === 'ArrowRight' || e.key === 'Space') {
        nextSlide();
      } else if (e.key === 'ArrowLeft') {
        prevSlide();
      } else if (e.key === 'Escape') {
        navigate('/');
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [currentSlide]);

  const nextSlide = () => {
    if (currentSlide < slides.length - 1) setCurrentSlide(prev => prev + 1);
  };

  const prevSlide = () => {
    if (currentSlide > 0) setCurrentSlide(prev => prev - 1);
  };

  // Three.js Interactive Background
  useEffect(() => {
    if (!canvasRef.current) return;
    const container = canvasRef.current;

    const scene = new THREE.Scene();
    scene.fog = new THREE.FogExp2(0x050a10, 0.05);

    const camera = new THREE.PerspectiveCamera(75, window.innerWidth / window.innerHeight, 0.1, 1000);
    camera.position.z = 20;

    const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    container.appendChild(renderer.domElement);

    // Particles
    const particlesGeometry = new THREE.BufferGeometry();
    const particlesCount = 1500;
    const posArray = new Float32Array(particlesCount * 3);
    
    for(let i = 0; i < particlesCount * 3; i++) {
      posArray[i] = (Math.random() - 0.5) * 60;
    }
    
    particlesGeometry.setAttribute('position', new THREE.BufferAttribute(posArray, 3));
    
    // Create a circular texture for particles
    const canvas = document.createElement('canvas');
    canvas.width = 16;
    canvas.height = 16;
    const context = canvas.getContext('2d');
    const gradient = context.createRadialGradient(8, 8, 0, 8, 8, 8);
    gradient.addColorStop(0, 'rgba(0, 240, 255, 1)');
    gradient.addColorStop(1, 'rgba(0, 240, 255, 0)');
    context.fillStyle = gradient;
    context.fillRect(0, 0, 16, 16);
    const texture = new THREE.CanvasTexture(canvas);

    const particlesMaterial = new THREE.PointsMaterial({
      size: 0.15,
      map: texture,
      transparent: true,
      blending: THREE.AdditiveBlending,
      depthWrite: false
    });
    
    const particlesMesh = new THREE.Points(particlesGeometry, particlesMaterial);
    scene.add(particlesMesh);

    // Floating Geometric Shapes (Abstract representation of agents/data)
    const shapesGroup = new THREE.Group();
    scene.add(shapesGroup);

    const mat = new THREE.MeshPhysicalMaterial({
      color: 0x0f172a,
      emissive: 0x00f0ff,
      emissiveIntensity: 0.2,
      roughness: 0.2,
      metalness: 0.8,
      wireframe: true,
      transparent: true,
      opacity: 0.15
    });

    for(let i = 0; i < 15; i++) {
      const geo = i % 2 === 0 ? new THREE.IcosahedronGeometry(Math.random() * 2 + 1, 0) : new THREE.TorusGeometry(Math.random() * 2 + 1, 0.2, 16, 32);
      const mesh = new THREE.Mesh(geo, mat);
      mesh.position.set((Math.random() - 0.5) * 40, (Math.random() - 0.5) * 30, (Math.random() - 0.5) * 20 - 10);
      mesh.rotation.set(Math.random() * Math.PI, Math.random() * Math.PI, 0);
      
      // Store random rotation speeds
      mesh.userData = {
        rx: (Math.random() - 0.5) * 0.01,
        ry: (Math.random() - 0.5) * 0.01
      };
      
      shapesGroup.add(mesh);
    }

    // Mouse Interaction
    let mouseX = 0;
    let mouseY = 0;
    let targetX = 0;
    let targetY = 0;
    const windowHalfX = window.innerWidth / 2;
    const windowHalfY = window.innerHeight / 2;

    const onDocumentMouseMove = (event) => {
      mouseX = (event.clientX - windowHalfX);
      mouseY = (event.clientY - windowHalfY);
    };
    document.addEventListener('mousemove', onDocumentMouseMove);

    // Animation Loop
    let animationFrameId;
    let time = 0;

    const render = () => {
      time += 0.001;
      
      targetX = mouseX * 0.001;
      targetY = mouseY * 0.001;

      // Smooth camera movement
      camera.position.x += (targetX - camera.position.x) * 0.02;
      camera.position.y += (-targetY - camera.position.y) * 0.02;
      camera.lookAt(scene.position);

      particlesMesh.rotation.y = time * 0.1;
      particlesMesh.rotation.x = time * 0.05;

      shapesGroup.children.forEach(mesh => {
        mesh.rotation.x += mesh.userData.rx;
        mesh.rotation.y += mesh.userData.ry;
        mesh.position.y += Math.sin(time * 10 + mesh.position.x) * 0.01;
      });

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

    // Cleanup
    return () => {
      cancelAnimationFrame(animationFrameId);
      document.removeEventListener('mousemove', onDocumentMouseMove);
      window.removeEventListener('resize', handleResize);
      if (container && renderer.domElement) {
        container.removeChild(renderer.domElement);
      }
      particlesGeometry.dispose();
      particlesMaterial.dispose();
      texture.dispose();
      mat.dispose();
      renderer.dispose();
    };
  }, []);

  return (
    <div className="presentation-container">
      {/* Three.js Background */}
      <div ref={canvasRef} className="pres-bg-canvas" />

      {/* Slide Content */}
      <div className="pres-content-wrapper">
        <AnimatePresence mode="wait">
          <motion.div
            key={currentSlide}
            initial={{ opacity: 0, y: 30, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -30, scale: 0.95 }}
            transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
            className="pres-slide"
          >
            {slides[currentSlide].content}
          </motion.div>
        </AnimatePresence>
      </div>

      {/* Controls */}
      <div className="pres-controls">
        <button className="pres-btn" onClick={() => navigate('/')} title="Exit (Esc)">
          <i className="ri-close-line"></i>
        </button>
        <div style={{ width: '1px', height: '20px', background: 'rgba(255,255,255,0.2)' }}></div>
        <button className="pres-btn" onClick={prevSlide} disabled={currentSlide === 0}>
          <i className="ri-arrow-left-s-line"></i>
        </button>
        <span className="pres-progress">{currentSlide + 1} / {slides.length}</span>
        <button className="pres-btn" onClick={nextSlide} disabled={currentSlide === slides.length - 1}>
          <i className="ri-arrow-right-s-line"></i>
        </button>
      </div>
    </div>
  );
}
