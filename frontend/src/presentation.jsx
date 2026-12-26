import React, { useEffect, useRef, useState } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { motion as Motion, useScroll, useTransform, useInView } from 'framer-motion';
import * as THREE from 'three';
import { 
  Brain, 
  Files, 
  CheckCircle, 
  Database, 
  Wrench,
  Cube,
  TreeStructure,
  Warning,
  Cpu,
  ShareNetwork,
  Fire,
  Check,
  ListChecks,
  ClockCounterClockwise,
  FileText,
  User,
  ArrowRight,
  Sparkle,
  Shield,
  ArrowsSplit,
  Path as PathIcon,
  Lightning
} from '@phosphor-icons/react';
import './presentation.css';

// --- Img2Threejs Rasterization Helpers ---
function generateFallbackShape(count = 4000) {
  const positions = [];
  for (let i = 0; i < count; i++) {
    const theta = Math.random() * Math.PI * 2;
    const phi = Math.acos((Math.random() * 2) - 1);
    const r = 9 + Math.random() * 3.5;
    positions.push(
      r * Math.sin(phi) * Math.cos(theta),
      r * Math.sin(phi) * Math.sin(theta),
      r * Math.cos(phi)
    );
  }
  return positions;
}

function getParticleShapeText(text, scale = 1.0) {
  try {
    const canvas = document.createElement('canvas');
    canvas.width = 1024;
    canvas.height = 512;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    
    ctx.fillStyle = '#000000';
    ctx.fillRect(0, 0, 1024, 512);
    
    ctx.fillStyle = '#ffffff';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';

    // For two-word text like THANK YOU, split and stack
    if (text.includes(' ')) {
      const words = text.split(' ');
      ctx.font = '900 130px Inter, sans-serif';
      const lineH = 145;
      const startY = 256 - (lineH * (words.length - 1)) / 2;
      words.forEach((word, idx) => {
        ctx.fillText(word, 512, startY + idx * lineH);
      });
    } else {
      ctx.font = '900 170px Inter, sans-serif';
      ctx.fillText(text, 512, 256);
    }
    
    const imgData = ctx.getImageData(0, 0, 1024, 512);
    const data = imgData.data;
    
    const positions = [];
    for (let y = 0; y < 512; y += 2) { 
      for (let x = 0; x < 1024; x += 2) {
        const i = (y * 1024 + x) * 4;
        if (data[i] > 110) {
          positions.push((x - 512) * 0.04 * scale, -(y - 256) * 0.04 * scale, 0);
        }
      }
    }
    return positions.length > 0 ? positions : generateFallbackShape();
  } catch {
    return generateFallbackShape();
  }
}

async function getParticleShapeIcon(IconComponent, scale = 1.25) {
  let svgString = '';
  try {
    if (typeof renderToStaticMarkup === 'function') {
      svgString = renderToStaticMarkup(<IconComponent size={300} color="white" weight="regular" />);
    }
  } catch (err) {
    console.warn("SVG render notice:", err);
  }

  if (!svgString) {
    return generateFallbackShape();
  }
  
  return new Promise((resolve) => {
    try {
      const img = new Image();
      img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svgString);
      img.onload = () => {
        try {
          const canvas = document.createElement('canvas');
          canvas.width = 512;
          canvas.height = 512;
          const ctx = canvas.getContext('2d', { willReadFrequently: true });
          ctx.fillStyle = '#000000';
          ctx.fillRect(0, 0, 512, 512);
          ctx.drawImage(img, 106, 106, 300, 300); 
          
          const imgData = ctx.getImageData(0, 0, 512, 512).data;
          const positions = [];
          for (let y = 0; y < 512; y += 2) { 
            for (let x = 0; x < 512; x += 2) {
              const i = (y * 512 + x) * 4;
              if (imgData[i] > 90) { 
                positions.push((x - 256) * 0.06 * scale, -(y - 256) * 0.06 * scale, 0);
              }
            }
          }
          resolve(positions.length > 0 ? positions : generateFallbackShape());
        } catch {
          resolve(generateFallbackShape());
        }
      };
      img.onerror = () => {
        resolve(generateFallbackShape());
      };
      setTimeout(() => {
        resolve(generateFallbackShape());
      }, 600);
    } catch {
      resolve(generateFallbackShape());
    }
  });
}

// Fixed ScrollSection: Slide 0 is 100% visible immediately at scrollYProgress = 0
const ScrollSection = ({ children, scrollYProgress, index, totalSections, fullWidth = false }) => {
  const sectionStart = index / totalSections;
  const sectionPeak = (index + 0.5) / totalSections;
  const sectionEnd = (index + 1) / totalSections;

  const opacity = useTransform(
    scrollYProgress,
    index === 0
      ? [0, sectionPeak, sectionEnd]
      : index === totalSections - 1
      ? [sectionStart, sectionPeak, 1]
      : [sectionStart, sectionPeak - 0.04, sectionPeak + 0.04, sectionEnd],
    index === 0
      ? [1, 1, 0]
      : index === totalSections - 1
      ? [0, 1, 1]
      : [0, 1, 1, 0]
  );
  
  const y = useTransform(
    scrollYProgress,
    index === 0
      ? [0, sectionPeak]
      : [sectionStart, sectionPeak],
    index === 0
      ? [0, 0]
      : [25, 0]
  );

  return (
    <div className="pres-section">
      <Motion.div style={{ opacity, y }} className={fullWidth ? "pres-content-full" : "pres-content-box"}>
        {children}
      </Motion.div>
    </div>
  );
};

// Interactive Animated FileRAG Architecture Diagram Component
const NodeObj = ({ isInView, x, y, icon: Icon, title, desc, delay, accent = "#00f5ff" }) => (
    <foreignObject x={x - 80} y={y - 80} width="160" height="160">
      <Motion.div 
        initial={{ scale: 0, opacity: 0 }}
        animate={isInView ? { scale: 1, opacity: 1 } : { scale: 0, opacity: 0 }}
        transition={{ delay, duration: 0.45, type: "spring" }}
        className="pres-workflow-node"
        style={{ borderColor: `${accent}55` }}
      >
        {React.createElement(Icon, { weight: "regular", className: "pres-node-icon", style: { color: accent }, "aria-hidden": true })}
        <div className="pres-node-title">{title}</div>
        <div className="pres-node-desc">{desc}</div>
      </Motion.div>
    </foreignObject>
  );

const FileRagArchitectureDiagram = () => {
  const containerRef = useRef(null);
  const isInView = useInView(containerRef, { once: false, margin: "-10%" });

  const pathVariants = {
    hidden: { pathLength: 0, opacity: 0 },
    visible: { 
      pathLength: 1, 
      opacity: 0.65,
      transition: { duration: 1.5, ease: "easeInOut" }
    }
  };

  const dotVariants = {
    animate: {
      offsetDistance: ["0%", "100%"],
      transition: {
        duration: 3.0,
        ease: "linear",
        repeat: Infinity
      }
    }
  };

  return (
    <div ref={containerRef} className="pres-workflow-container">
      <svg viewBox="0 0 1000 520" className="pres-workflow-svg">
        <defs>
          <linearGradient id="ragLineGrad" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#00f5ff" />
            <stop offset="50%" stopColor="#3b82f6" />
            <stop offset="100%" stopColor="#c084fc" />
          </linearGradient>
          <filter id="ragGlow" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur stdDeviation="5" result="blur" />
            <feComposite in="SourceGraphic" in2="blur" operator="over" />
          </filter>
        </defs>

        {/* Connecting Data Paths */}
        <Motion.path id="fp1" d="M 120 260 L 270 260" stroke="url(#ragLineGrad)" strokeWidth="3" fill="none" 
          variants={pathVariants} initial="hidden" animate={isInView ? "visible" : "hidden"} />
        
        {/* Branch: Drift check -> Distill Buffer or Direct */}
        <Motion.path id="fp2" d="M 270 260 C 340 260, 340 130, 430 130" stroke="url(#ragLineGrad)" strokeWidth="3" fill="none" 
          variants={pathVariants} initial="hidden" animate={isInView ? "visible" : "hidden"} />
        <Motion.path id="fp3" d="M 270 260 C 340 260, 340 390, 430 390" stroke="url(#ragLineGrad)" strokeWidth="3" fill="none" 
          variants={pathVariants} initial="hidden" animate={isInView ? "visible" : "hidden"} />

        {/* Distillation path to Soul File */}
        <Motion.path id="fp4" d="M 590 130 L 650 130" stroke="url(#ragLineGrad)" strokeWidth="3" fill="none" 
          variants={pathVariants} initial="hidden" animate={isInView ? "visible" : "hidden"} />
        
        {/* Soul file feeds Hybrid Retriever */}
        <Motion.path id="fp5" d="M 730 190 C 730 240, 510 320, 510 390" stroke="url(#ragLineGrad)" strokeWidth="2.5" strokeDasharray="5,5" fill="none" 
          variants={pathVariants} initial="hidden" animate={isInView ? "visible" : "hidden"} />

        {/* Hybrid Retriever to Context Scope & LLM */}
        <Motion.path id="fp6" d="M 590 390 L 730 390" stroke="url(#ragLineGrad)" strokeWidth="3" fill="none" 
          variants={pathVariants} initial="hidden" animate={isInView ? "visible" : "hidden"} />
        <Motion.path id="fp7" d="M 890 390 L 940 260" stroke="url(#ragLineGrad)" strokeWidth="3" fill="none" 
          variants={pathVariants} initial="hidden" animate={isInView ? "visible" : "hidden"} />
        <Motion.path id="fp8" d="M 810 130 C 880 130, 900 200, 940 260" stroke="url(#ragLineGrad)" strokeWidth="2" strokeDasharray="4,4" fill="none" 
          variants={pathVariants} initial="hidden" animate={isInView ? "visible" : "hidden"} />

        {/* Nodes */}
        <NodeObj isInView={isInView} x={100} y={260} icon={User} title="User Prompt" desc="Incoming Turn" delay={0.1} accent="#00f5ff" />
        <NodeObj isInView={isInView} x={270} y={260} icon={Brain} title="Topic Drift" desc="Cosine < 0.25" delay={0.2} accent="#3b82f6" />
        <NodeObj isInView={isInView} x={510} y={130} icon={ArrowsSplit} title="Distillation" desc="Groq Llama-70B" delay={0.35} accent="#c084fc" />
        <NodeObj isInView={isInView} x={730} y={130} icon={FileText} title="Soul File" desc="users/{id}.txt" delay={0.5} accent="#10b981" />
        <NodeObj isInView={isInView} x={510} y={390} icon={TreeStructure} title="Hybrid Search" desc="BM25 + ChromaDB" delay={0.4} accent="#38bdf8" />
        <NodeObj isInView={isInView} x={810} y={390} icon={ShareNetwork} title="Context Scope" desc="Top-K Fused" delay={0.6} accent="#c084fc" />
        <NodeObj isInView={isInView} x={940} y={260} icon={Cpu} title="LLM Response" desc="Grounded Stream" delay={0.75} accent="#00f5ff" />

        {/* Pulsing Signal Particles on Paths */}
        {isInView && (
          <>
            <Motion.circle r="5" fill="#00f5ff" filter="url(#ragGlow)" variants={dotVariants} animate="animate" style={{ offsetPath: "path('M 120 260 L 270 260')" }} />
            <Motion.circle r="5" fill="#c084fc" filter="url(#ragGlow)" variants={dotVariants} animate="animate" style={{ offsetPath: "path('M 270 260 C 340 260, 340 130, 430 130')" }} />
            <Motion.circle r="5" fill="#38bdf8" filter="url(#ragGlow)" variants={dotVariants} animate="animate" style={{ offsetPath: "path('M 270 260 C 340 260, 340 390, 430 390')" }} />
            <Motion.circle r="5" fill="#10b981" filter="url(#ragGlow)" variants={dotVariants} animate="animate" style={{ offsetPath: "path('M 590 130 L 650 130')" }} />
            <Motion.circle r="5" fill="#c084fc" filter="url(#ragGlow)" variants={dotVariants} animate="animate" style={{ offsetPath: "path('M 590 390 L 730 390')" }} />
            <Motion.circle r="5" fill="#00f5ff" filter="url(#ragGlow)" variants={dotVariants} animate="animate" style={{ offsetPath: "path('M 890 390 L 940 260')" }} />
          </>
        )}
      </svg>
    </div>
  );
};

export default function Presentation() {
  const canvasRef = useRef(null);
  const scrollRef = useRef(null);
  
  const { scrollYProgress } = useScroll({ container: scrollRef });
  // 9 Total Sections for FileRAG Presentation
  const totalSections = 9; 
  const [isLoaded, setIsLoaded] = useState(false);

  useEffect(() => {
    if (!canvasRef.current) return;
    const container = canvasRef.current;

    const scene = new THREE.Scene();
    
    const camera = new THREE.PerspectiveCamera(60, window.innerWidth / window.innerHeight, 0.1, 1000);
    camera.position.set(0, 0, 28); 

    const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.domElement.setAttribute('role', 'img');
    renderer.domElement.setAttribute('aria-label', 'Interactive 3D particle background for FileRAG Memory Architecture.');
    container.appendChild(renderer.domElement);

    let animationFrameId;
    let particles, geometry, posAttribute, posArray, shapes, maxParticles;
    const clock = new THREE.Clock();
    let scrollProgress = 0;

    const unsubscribeScroll = scrollYProgress.on("change", (latest) => {
      scrollProgress = latest;
    });

    async function initParticles() {
      // 9 Dedicated Particle Morph States
      const shape0 = getParticleShapeText("FILERAG", 1.35);           // 0: Title — text
      const shape1 = await getParticleShapeIcon(Brain, 1.25);          // 1: LLM Memory
      const shape2 = await getParticleShapeIcon(Warning, 1.25);        // 2: The Problem
      const shape3 = await getParticleShapeIcon(Shield, 1.25);         // 3: FileRAG Solution (Shield = protection)
      const shape4 = await getParticleShapeIcon(TreeStructure, 1.25);  // 4: Architecture
      const shape5 = await getParticleShapeIcon(ArrowsSplit, 1.25);    // 5: Workflow (split/branch)
      const shape6 = await getParticleShapeIcon(Cube, 1.25);           // 6: Tech Stack
      const shape7 = await getParticleShapeIcon(CheckCircle, 1.25);    // 7: Conclusion
      const shape8 = getParticleShapeText("THANK YOU", 0.9);           // 8: Thank You — smaller scale to fit

      shapes = [shape0, shape1, shape2, shape3, shape4, shape5, shape6, shape7, shape8];

      maxParticles = 0;
      shapes.forEach(shape => { if (shape.length / 3 > maxParticles) maxParticles = shape.length / 3; });
      maxParticles = Math.max(maxParticles, 16000); 

      shapes.forEach(shape => {
        const originalLen = shape.length;
        if (originalLen === 0) return;
        
        let i = 0;
        while (shape.length < maxParticles * 3) {
          shape.push(
            shape[i] + (Math.random() - 0.5) * 0.1,
            shape[i+1] + (Math.random() - 0.5) * 0.1,
            shape[i+2] + (Math.random() - 0.5) * 0.1
          );
          i = (i + 3) % originalLen;
        }
      });

      geometry = new THREE.BufferGeometry();
      const initialPositions = new Float32Array(maxParticles * 3);
      for(let i=0; i < maxParticles * 3; i++) {
        initialPositions[i] = shapes[0][i];
      }
      
      geometry.setAttribute('position', new THREE.BufferAttribute(initialPositions, 3));
      
      // High-Luminance Additive Blending Material
      const material = new THREE.PointsMaterial({
        size: 0.44, 
        color: 0x00f5ff,
        transparent: true,
        opacity: 1.0, 
        blending: THREE.AdditiveBlending,
        depthWrite: false
      });

      particles = new THREE.Points(geometry, material);
      particles.position.x = 0; 
      scene.add(particles);

      posAttribute = geometry.attributes.position;
      posArray = posAttribute.array;
      
      setIsLoaded(true);
      renderLoop();
    }

    const renderLoop = () => {
      const dt = clock.getDelta();
      
      const targetIndexFloat = scrollProgress * (totalSections - 1);
      const targetIndex = Math.floor(targetIndexFloat);
      const nextIndex = Math.min(targetIndex + 1, totalSections - 1);
      const transitionPhase = targetIndexFloat - targetIndex;

      const easedPhase = transitionPhase < 0.5 
        ? 2 * transitionPhase * transitionPhase 
        : 1 - Math.pow(-2 * transitionPhase + 2, 2) / 2;

      const offsetRight = window.innerWidth > 768 ? 14 : 0;
      
      let targetPosX = 0;
      if (targetIndexFloat < 1) {
        targetPosX = easedPhase * offsetRight;
      } else if (targetIndexFloat >= 1 && targetIndexFloat < totalSections - 2) {
        targetPosX = offsetRight;
      } else if (targetIndexFloat >= totalSections - 2) {
        targetPosX = offsetRight - ((targetIndexFloat - (totalSections - 2)) * offsetRight);
      }
      
      particles.position.x += (targetPosX - particles.position.x) * (dt * 5);

      const currentShape = shapes[targetIndex];
      const nextShape = shapes[nextIndex];

      for (let i = 0; i < maxParticles * 3; i += 3) {
        const targetX = currentShape[i] + (nextShape[i] - currentShape[i]) * easedPhase;
        const targetY = currentShape[i+1] + (nextShape[i+1] - currentShape[i+1]) * easedPhase;
        const targetZ = currentShape[i+2] + (nextShape[i+2] - currentShape[i+2]) * easedPhase;
        
        const isSettled = (easedPhase < 0.05 || easedPhase > 0.95);
        const noiseFactor = isSettled ? 0 : 0.45;
        
        const noiseX = Math.sin(clock.elapsedTime * 2 + i) * noiseFactor;
        const noiseY = Math.cos(clock.elapsedTime * 2 + i) * noiseFactor;
        const noiseZ = Math.sin(clock.elapsedTime * 3 + i) * noiseFactor;

        posArray[i] += ((targetX + noiseX) - posArray[i]) * (dt * 8);
        posArray[i+1] += ((targetY + noiseY) - posArray[i+1]) * (dt * 8);
        posArray[i+2] += ((targetZ + noiseZ) - posArray[i+2]) * (dt * 8);
      }

      posAttribute.needsUpdate = true;

      particles.rotation.y = Math.sin(clock.elapsedTime * 0.4) * 0.04;
      particles.rotation.x = Math.cos(clock.elapsedTime * 0.22) * 0.02;

      renderer.render(scene, camera);
      animationFrameId = requestAnimationFrame(renderLoop);
    };

    initParticles();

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
      if (geometry) geometry.dispose();
      scene.traverse(child => {
        if (child.isPoints) child.material.dispose();
      });
      renderer.dispose();
    };
  }, [scrollYProgress]);

  return (
    <>
      <div className="pres-scroll-indicator">
        <span>Scroll</span>
      </div>

      <div ref={canvasRef} className="pres-bg-canvas" />
      <div className="pres-scrim" style={{ pointerEvents: 'none' }} />

      {!isLoaded && (
        <div style={{ position: 'fixed', top: '50%', left: '50%', transform: 'translate(-50%, -50%)', zIndex: 100, color: '#00f5ff', fontWeight: 700, letterSpacing: '0.05em' }}>
          INITIALIZING FILERAG VISUAL ENGINE...
        </div>
      )}

      <div ref={scrollRef} className="pres-scroll-container">
        
        {/* SLIDE 0: TITLE — particles only, no UI overlay */}
        <ScrollSection scrollYProgress={scrollYProgress} index={0} totalSections={totalSections}>
        </ScrollSection>

        {/* SLIDE 1: WHAT IS LLM MEMORY */}
        <ScrollSection scrollYProgress={scrollYProgress} index={1} totalSections={totalSections}>
          <div className="pres-subheading">Core Concept</div>
          <h2 className="pres-heading">What is LLM Memory?</h2>
          <p className="pres-lead-text">
            LLMs are stateless — every session starts from zero. Memory gives them continuity.
          </p>

          <div className="pres-cards-grid pres-cards-grid-4">
            <div className="pres-card">
              <div className="pres-card-header">
                <Brain weight="regular" className="pres-card-icon" />
                <h3 className="pres-card-title">Cognitive Continuity</h3>
              </div>
              <p className="pres-card-desc">
                Remembers user identity, projects, and preferences across sessions — not just recent chit-chat.
              </p>
              <span className="pres-card-highlight">Persistent mental model</span>
            </div>

            <div className="pres-card">
              <div className="pres-card-header">
                <User weight="regular" className="pres-card-icon" />
                <h3 className="pres-card-title">Facts, Not Tokens</h3>
              </div>
              <p className="pres-card-desc">
                True memory extracts high-signal facts — tools, OS, goals — not raw transcript dumps.
              </p>
              <span className="pres-card-highlight">High-signal distillation</span>
            </div>

            <div className="pres-card">
              <div className="pres-card-header">
                <FileText weight="regular" className="pres-card-icon" />
                <h3 className="pres-card-title">Soul File Concept</h3>
              </div>
              <p className="pres-card-desc">
                A single human-readable .txt file that stores everything the AI knows about you — only 18 KB.
              </p>
              <span className="pres-card-highlight">Plain text, user-owned</span>
            </div>

            <div className="pres-card">
              <div className="pres-card-header">
                <Database weight="regular" className="pres-card-icon" />
                <h3 className="pres-card-title">Zero Cloud Dependency</h3>
              </div>
              <p className="pres-card-desc">
                No external servers, no monthly fees. Memory lives on disk — fully private, fully local.
              </p>
              <span className="pres-card-highlight">Local-first architecture</span>
            </div>
          </div>

          <div className="pres-stat-row">
            <div className="pres-stat-pill">
              <span className="pres-stat-num">18 KB</span>
              <span className="pres-stat-label">Soul File @ 1k+ Turns</span>
            </div>
            <div className="pres-stat-pill">
              <span className="pres-stat-num">100%</span>
              <span className="pres-stat-label">Recall Accuracy</span>
            </div>
            <div className="pres-stat-pill">
              <span className="pres-stat-num">240×</span>
              <span className="pres-stat-label">Smaller than Vector DB</span>
            </div>
            <div className="pres-stat-pill">
              <span className="pres-stat-num">&lt;15ms</span>
              <span className="pres-stat-label">Retrieval Latency</span>
            </div>
          </div>
        </ScrollSection>

        {/* SLIDE 2: THE PROBLEM */}
        <ScrollSection scrollYProgress={scrollYProgress} index={2} totalSections={totalSections}>
          <div className="pres-subheading">System Diagnostic</div>
          <h2 className="pres-heading">The Memory Crisis</h2>
          <p className="pres-lead-text">
            Existing approaches fail hard at scale — they're volatile, bloated, or both.
          </p>

          <div className="pres-cards-grid pres-cards-grid-3">
            <div className="pres-card pres-card-danger">
              <div className="pres-card-header">
                <Warning weight="regular" className="pres-card-icon" style={{ color: '#ef4444' }} />
                <h3 className="pres-card-title">In-Memory Dicts</h3>
              </div>
              <p className="pres-card-desc">
                Wiped on restart. 0% recall after 500 turns — context window overflow.
              </p>
              <span className="pres-card-highlight" style={{ color: '#ef4444' }}>0% @ 500 turns ❌</span>
            </div>

            <div className="pres-card pres-card-danger">
              <div className="pres-card-header">
                <ClockCounterClockwise weight="regular" className="pres-card-icon" style={{ color: '#ef4444' }} />
                <h3 className="pres-card-title">Redis Sliding Windows</h3>
              </div>
              <p className="pres-card-desc">
                Old facts silently evicted. User identity buried under recent trivia.
              </p>
              <span className="pres-card-highlight" style={{ color: '#ef4444' }}>TTL data loss ❌</span>
            </div>

            <div className="pres-card pres-card-danger">
              <div className="pres-card-header">
                <Database weight="regular" className="pres-card-icon" style={{ color: '#ef4444' }} />
                <h3 className="pres-card-title">Naive Vector DBs</h3>
              </div>
              <p className="pres-card-desc">
                4.3 MB at 1k turns → ~4.2 GB at 100k. False-positive matches, 67% accuracy.
              </p>
              <span className="pres-card-highlight" style={{ color: '#f59e0b' }}>67% accuracy ⚠️</span>
            </div>
          </div>

          <div className="pres-compare-row">
            <div className="pres-compare-cell pres-compare-bad">
              <span className="pres-compare-label">In-Memory Dict</span>
              <span className="pres-compare-val">0% recall</span>
            </div>
            <div className="pres-compare-cell pres-compare-bad">
              <span className="pres-compare-label">Redis Cache</span>
              <span className="pres-compare-val">0% recall</span>
            </div>
            <div className="pres-compare-cell pres-compare-warn">
              <span className="pres-compare-label">Vector DB</span>
              <span className="pres-compare-val">67% recall</span>
            </div>
            <div className="pres-compare-cell pres-compare-good">
              <span className="pres-compare-label">FileRAG</span>
              <span className="pres-compare-val">100% recall ✓</span>
            </div>
          </div>
        </ScrollSection>

        {/* SLIDE 3: HOW FILERAG SOLVES IT */}
        <ScrollSection scrollYProgress={scrollYProgress} index={3} totalSections={totalSections}>
          <div className="pres-subheading">Core Innovation</div>
          <h2 className="pres-heading">How FileRAG Solves It</h2>
          <p className="pres-lead-text">
            Conversations distilled into a compact <strong>.txt soul file</strong> — then retrieved with hybrid search.
          </p>

          <div className="pres-cards-grid">
            <div className="pres-card pres-card-success">
              <div className="pres-card-header">
                <ArrowsSplit weight="regular" className="pres-card-icon" style={{ color: '#10b981' }} />
                <h3 className="pres-card-title">Topic-Drift Distillation</h3>
              </div>
              <p className="pres-card-desc">
                Cosine similarity monitored every turn. Drops below 0.25 → distillation fires immediately.
              </p>
              <span className="pres-card-highlight" style={{ color: '#10b981' }}>Drift threshold: 0.25</span>
            </div>

            <div className="pres-card pres-card-success">
              <div className="pres-card-header">
                <ListChecks weight="regular" className="pres-card-icon" style={{ color: '#10b981' }} />
                <h3 className="pres-card-title">92% Deduplication</h3>
              </div>
              <p className="pres-card-desc">
                Near-duplicate chunks rejected at &gt;92% similarity. Keeps the file at 18 KB over 1k+ turns.
              </p>
              <span className="pres-card-highlight" style={{ color: '#10b981' }}>18 KB after 1000 turns</span>
            </div>

            <div className="pres-card pres-card-success">
              <div className="pres-card-header">
                <TreeStructure weight="regular" className="pres-card-icon" style={{ color: '#10b981' }} />
                <h3 className="pres-card-title">Hybrid BM25 + Vector</h3>
              </div>
              <p className="pres-card-desc">
                BM25Okapi for exact keywords + ChromaDB cosine for semantic meaning. Best of both.
              </p>
              <span className="pres-card-highlight" style={{ color: '#10b981' }}>Fused Top-K retrieval</span>
            </div>

            <div className="pres-card pres-card-success">
              <div className="pres-card-header">
                <Shield weight="regular" className="pres-card-icon" style={{ color: '#10b981' }} />
                <h3 className="pres-card-title">Crash Interceptor</h3>
              </div>
              <p className="pres-card-desc">
                SIGINT/SIGTERM caught — emergency distillation before exit. Zero memory ever lost.
              </p>
              <span className="pres-card-highlight" style={{ color: '#10b981' }}>Zero memory loss</span>
            </div>
          </div>

          <div className="pres-stat-row">
            <div className="pres-stat-pill pres-stat-pill-green">
              <span className="pres-stat-num">18 KB</span>
              <span className="pres-stat-label">vs 4,338 KB Vector DB</span>
            </div>
            <div className="pres-stat-pill pres-stat-pill-green">
              <span className="pres-stat-num">100%</span>
              <span className="pres-stat-label">Recall @ 1000 Turns</span>
            </div>
            <div className="pres-stat-pill pres-stat-pill-green">
              <span className="pres-stat-num">Zero</span>
              <span className="pres-stat-label">Cloud Infrastructure</span>
            </div>
          </div>
        </ScrollSection>

        {/* SLIDE 4: ARCHITECTURE */}
        <ScrollSection scrollYProgress={scrollYProgress} index={4} totalSections={totalSections} fullWidth={true}>
          <div style={{ textAlign: 'center', marginBottom: '0.25rem' }}>
            <div className="pres-subheading" style={{ justifyContent: 'center' }}>System Topology</div>
            <h2 className="pres-heading" style={{ margin: '0 auto' }}>FileRAG Architecture</h2>
          </div>
          <FileRagArchitectureDiagram />
        </ScrollSection>

        {/* SLIDE 5: WORKFLOW */}
        <ScrollSection scrollYProgress={scrollYProgress} index={5} totalSections={totalSections} fullWidth={true}>
          <div className="pres-subheading">Execution Lifecycle</div>
          <h2 className="pres-heading">How It Runs</h2>
          <p className="pres-lead-text">
            4 deterministic stages on every turn — no hallucinated personal facts.
          </p>

          <div className="pres-steps-container">
            <div className="pres-step-box">
              <span className="pres-step-num">Step 01</span>
              <h4 className="pres-step-heading">Topic Drift Check</h4>
              <p className="pres-step-text">
                Embed input via all-MiniLM-L6-v2. Compare cosine vs. trailing 4 turns. &lt; 0.25 → distill now.
              </p>
              <span className="pres-step-metric">&lt; 15ms</span>
            </div>

            <div className="pres-step-box">
              <span className="pres-step-num">Step 02</span>
              <h4 className="pres-step-heading">Hybrid Retrieval</h4>
              <p className="pres-step-text">
                BM25 scores keywords (threshold 0.5) in parallel with ChromaDB semantic search (threshold 0.25). Top-K fused.
              </p>
              <span className="pres-step-metric">Top-K fused</span>
            </div>

            <div className="pres-step-box">
              <span className="pres-step-num">Step 03</span>
              <h4 className="pres-step-heading">Grounded Generation</h4>
              <p className="pres-step-text">
                Retrieved memories injected with guardrails: "Use memory ONLY when relevant. Never force facts."
              </p>
              <span className="pres-step-metric">Groq Llama 3.3 70B</span>
            </div>

            <div className="pres-step-box">
              <span className="pres-step-num">Step 04</span>
              <h4 className="pres-step-heading">Buffer & Distil</h4>
              <p className="pres-step-text">
                Turn appended to disk buffer. Every 5 turns (or on shutdown), Groq distils to .txt + syncs ChromaDB.
              </p>
              <span className="pres-step-metric">Soul file ✓</span>
            </div>
          </div>
        </ScrollSection>

        {/* SLIDE 6: TECH STACK */}
        <ScrollSection scrollYProgress={scrollYProgress} index={6} totalSections={totalSections}>
          <div className="pres-subheading">Engineering Foundation</div>
          <h2 className="pres-heading">The Tech Stack</h2>
          <p className="pres-lead-text">
            Lightweight, open-source, local-first. No cloud databases. No Docker.
          </p>

          <div className="pres-tech-grid pres-tech-grid-5">
            <div className="pres-tech-card">
              <Cpu weight="regular" className="pres-tech-icon" style={{ color: '#00f5ff' }} aria-hidden="true" />
              <div className="pres-tech-name">Groq API</div>
              <div className="pres-tech-role">Llama-3.3-70B inference</div>
            </div>

            <div className="pres-tech-card">
              <Brain weight="regular" className="pres-tech-icon" style={{ color: '#c084fc' }} aria-hidden="true" />
              <div className="pres-tech-name">SentenceTransformers</div>
              <div className="pres-tech-role">all-MiniLM-L6-v2</div>
            </div>

            <div className="pres-tech-card">
              <ListChecks weight="regular" className="pres-tech-icon" style={{ color: '#38bdf8' }} aria-hidden="true" />
              <div className="pres-tech-name">Rank-BM25</div>
              <div className="pres-tech-role">Okapi BM25 lexical</div>
            </div>

            <div className="pres-tech-card">
              <Database weight="regular" className="pres-tech-icon" style={{ color: '#f59e0b' }} aria-hidden="true" />
              <div className="pres-tech-name">ChromaDB</div>
              <div className="pres-tech-role">Local HNSW vector store</div>
            </div>

            <div className="pres-tech-card">
              <Lightning weight="regular" className="pres-tech-icon" style={{ color: '#eab308' }} aria-hidden="true" />
              <div className="pres-tech-name">Python 3.12 + UV</div>
              <div className="pres-tech-role">Ultra-fast runtime</div>
            </div>
          </div>
        </ScrollSection>

        {/* SLIDE 7: CONCLUSION */}
        <ScrollSection scrollYProgress={scrollYProgress} index={7} totalSections={totalSections}>
          <div className="pres-subheading">Empirical Verdict</div>
          <h2 className="pres-heading">Benchmark Results</h2>
          <p className="pres-lead-text">
            FileRAG outperforms all baselines on accuracy, storage, and sovereignty.
          </p>

          <div className="pres-verdict-grid">
            <div className="pres-metric-card">
              <div className="pres-metric-number">100%</div>
              <div className="pres-metric-title">Recall @ 1,000+ Turns</div>
              <div className="pres-metric-detail">
                Dict & Redis: 0% after 500 turns. Vector DB: 67%. FileRAG: 100%.
              </div>
            </div>

            <div className="pres-metric-card">
              <div className="pres-metric-number">240×</div>
              <div className="pres-metric-title">Storage Compression</div>
              <div className="pres-metric-detail">
                18 KB soul file vs 4,338 KB raw vector DB at 1k turns.
              </div>
            </div>

            <div className="pres-metric-card">
              <div className="pres-metric-number">Zero</div>
              <div className="pres-metric-title">Infrastructure</div>
              <div className="pres-metric-detail">
                No Docker. No Redis. No cloud fees. Plain text — user owned.
              </div>
            </div>
          </div>

          <div className="pres-table-wrapper">
            <table className="pres-table">
              <thead>
                <tr>
                  <th>Architecture</th>
                  <th>Storage (1k turns)</th>
                  <th>Accuracy (1k turns)</th>
                  <th>Data Ownership</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>In-Memory Dict</td>
                  <td>69 KB (lost on reboot)</td>
                  <td style={{ color: '#ef4444' }}>0% ❌</td>
                  <td>Ephemeral</td>
                </tr>
                <tr>
                  <td>Redis Cache</td>
                  <td>67 KB (TTL truncated)</td>
                  <td style={{ color: '#ef4444' }}>0% ❌</td>
                  <td>Redis Server</td>
                </tr>
                <tr>
                  <td>Vector DB Only</td>
                  <td>4,338 KB (bloated)</td>
                  <td style={{ color: '#f59e0b' }}>67% ⚠️</td>
                  <td>Database Cluster</td>
                </tr>
                <tr className="highlight-row">
                  <td style={{ color: '#00f5ff' }}>FileRAG (Ours)</td>
                  <td style={{ color: '#10b981' }}>18 KB (.txt)</td>
                  <td style={{ color: '#10b981' }}>100% ✓</td>
                  <td style={{ color: '#00f5ff' }}>User Owned</td>
                </tr>
              </tbody>
            </table>
          </div>
        </ScrollSection>

        {/* SLIDE 8: THANK YOU — particle animation only */}
        <ScrollSection scrollYProgress={scrollYProgress} index={8} totalSections={totalSections}>
        </ScrollSection>

      </div>
    </>
  );
}
