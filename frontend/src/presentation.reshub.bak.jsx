import React, { useEffect, useRef, useState } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { motion, useScroll, useTransform, useInView } from 'framer-motion';
import * as THREE from 'three';
import { 
  FolderLock, 
  Brain, 
  Files, 
  CheckCircle, 
  Path as PathIcon, 
  Database, 
  Globe, 
  Wrench,
  Cube,
  Lightning,
  TreeStructure,
  Warning,
  Atom,
  Cpu,
  ShareNetwork,
  Fire,
  Check,
  Notepad,
  DownloadSimple,
  ListChecks,
  ClockCounterClockwise,
  Folders,
  TextAa,
  Robot,
  AppWindow,
  Lightbulb,
  FileText,
  User
} from '@phosphor-icons/react';
import './presentation.css';

// --- Img2Threejs Helper ---
function getParticleShapeText(text, scale = 1.5) {
  const canvas = document.createElement('canvas');
  canvas.width = 1024;
  canvas.height = 512;
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  
  ctx.fillStyle = '#000000';
  ctx.fillRect(0, 0, 1024, 512);
  
  ctx.fillStyle = '#ffffff';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = '900 160px Inter, sans-serif'; 
  ctx.fillText(text, 512, 256);
  
  const imgData = ctx.getImageData(0, 0, 1024, 512);
  const data = imgData.data;
  
  const positions = [];
  for (let y = 0; y < 512; y += 3) { 
    for (let x = 0; x < 1024; x += 3) {
      const i = (y * 1024 + x) * 4;
      if (data[i] > 128) {
        positions.push((x - 512) * 0.04 * scale, -(y - 256) * 0.04 * scale, 0);
      }
    }
  }
  return positions;
}

async function getParticleShapeIcon(IconComponent, scale = 1.2) {
  const svgString = renderToStaticMarkup(<IconComponent size={300} color="white" weight="regular" />);
  
  return new Promise((resolve) => {
    const img = new Image();
    img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svgString);
    img.onload = () => {
      const canvas = document.createElement('canvas');
      canvas.width = 512;
      canvas.height = 512;
      const ctx = canvas.getContext('2d', { willReadFrequently: true });
      ctx.fillStyle = '#000000';
      ctx.fillRect(0, 0, 512, 512);
      ctx.drawImage(img, 106, 106, 300, 300); 
      
      const imgData = ctx.getImageData(0, 0, 512, 512).data;
      const positions = [];
      for (let y = 0; y < 512; y += 3) {
        for (let x = 0; x < 512; x += 3) {
          const i = (y * 512 + x) * 4;
          if (imgData[i] > 100) { 
            positions.push((x - 256) * 0.06 * scale, -(y - 256) * 0.06 * scale, 0);
          }
        }
      }
      resolve(positions);
    };
  });
}

const ScrollSection = ({ children, scrollYProgress, index, totalSections, fullWidth = false }) => {
  const sectionStart = index / totalSections;
  const sectionPeak = (index + 0.5) / totalSections;
  const sectionEnd = (index + 1) / totalSections;

  const opacity = useTransform(
    scrollYProgress,
    [sectionStart, sectionPeak - 0.05, sectionPeak + 0.05, sectionEnd],
    [0, 1, 1, 0]
  );
  
  const y = useTransform(
    scrollYProgress,
    [sectionStart, sectionPeak],
    [40, 0]
  );

  return (
    <div className="pres-section">
      <motion.div style={{ opacity, y }} className={fullWidth ? "pres-content-full" : "pres-content-box"}>
        {children}
      </motion.div>
    </div>
  );
};

// SVG Animated Diagram Component
const AnimatedWorkflow = () => {
  const containerRef = useRef(null);
  const isInView = useInView(containerRef, { once: false, margin: "-20%" });

  const pathVariants = {
    hidden: { pathLength: 0, opacity: 0 },
    visible: { 
      pathLength: 1, 
      opacity: 0.5,
      transition: { duration: 1.5, ease: "easeInOut" }
    }
  };

  const dotVariants = {
    animate: {
      offsetDistance: ["0%", "100%"],
      transition: {
        duration: 3,
        ease: "linear",
        repeat: Infinity
      }
    }
  };

  const NodeObj = ({ x, y, icon: Icon, title, desc, delay }) => (
    <foreignObject x={x - 70} y={y - 70} width="140" height="140">
      <motion.div 
        initial={{ scale: 0, opacity: 0 }}
        animate={isInView ? { scale: 1, opacity: 1 } : { scale: 0, opacity: 0 }}
        transition={{ delay, duration: 0.5, type: "spring" }}
        className="pres-workflow-node"
      >
        <Icon weight="regular" className="pres-node-icon" aria-hidden="true" />
        <div className="pres-node-title">{title}</div>
        <div className="pres-node-desc">{desc}</div>
      </motion.div>
    </foreignObject>
  );

  return (
    <div ref={containerRef} className="pres-workflow-container">
      <svg viewBox="0 0 1000 600" className="pres-workflow-svg">
        <defs>
          <linearGradient id="lineGrad" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#9333ea" />
            <stop offset="50%" stopColor="#3b82f6" />
            <stop offset="100%" stopColor="#00f0ff" />
          </linearGradient>
          <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur stdDeviation="5" result="blur" />
            <feComposite in="SourceGraphic" in2="blur" operator="over" />
          </filter>
        </defs>

        <motion.path id="p1" d="M 120 300 L 250 300" stroke="url(#lineGrad)" strokeWidth="3" fill="none" 
          variants={pathVariants} initial="hidden" animate={isInView ? "visible" : "hidden"} />
        <motion.path id="p2" d="M 390 300 L 500 300" stroke="url(#lineGrad)" strokeWidth="3" fill="none" 
          variants={pathVariants} initial="hidden" animate={isInView ? "visible" : "hidden"} />
        <motion.path id="p3" d="M 640 300 C 700 300, 700 150, 760 150" stroke="url(#lineGrad)" strokeWidth="3" fill="none" 
          variants={pathVariants} initial="hidden" animate={isInView ? "visible" : "hidden"} />
        <motion.path id="p4" d="M 640 300 L 760 300" stroke="url(#lineGrad)" strokeWidth="3" fill="none" 
          variants={pathVariants} initial="hidden" animate={isInView ? "visible" : "hidden"} />
        <motion.path id="p5" d="M 640 300 C 700 300, 700 450, 760 450" stroke="url(#lineGrad)" strokeWidth="3" fill="none" 
          variants={pathVariants} initial="hidden" animate={isInView ? "visible" : "hidden"} />

        <NodeObj x={120} y={300} icon={User} title="Input" desc="User Query" delay={0.1} />
        <NodeObj x={320} y={300} icon={Brain} title="Memory" desc="Hybrid Context" delay={0.3} />
        <NodeObj x={570} y={300} icon={PathIcon} title="Classifier" desc="Intent Router" delay={0.5} />
        <NodeObj x={830} y={150} icon={Wrench} title="Executor" desc="DB Tools" delay={0.7} />
        <NodeObj x={830} y={300} icon={Globe} title="Search" desc="DuckDuckGo" delay={0.8} />
        <NodeObj x={830} y={450} icon={Lightning} title="Generator" desc="LLM Stream" delay={0.9} />

        {isInView && (
          <>
            <motion.circle r="4" fill="#fff" filter="url(#glow)" variants={dotVariants} animate="animate" style={{ offsetPath: "path('M 120 300 L 250 300')" }} />
            <motion.circle r="4" fill="#fff" filter="url(#glow)" variants={dotVariants} animate="animate" style={{ offsetPath: "path('M 390 300 L 500 300')" }} />
            <motion.circle r="4" fill="#fff" filter="url(#glow)" variants={dotVariants} animate="animate" style={{ offsetPath: "path('M 640 300 C 700 300, 700 150, 760 150')" }} />
            <motion.circle r="4" fill="#fff" filter="url(#glow)" variants={dotVariants} animate="animate" style={{ offsetPath: "path('M 640 300 L 760 300')" }} />
            <motion.circle r="4" fill="#fff" filter="url(#glow)" variants={dotVariants} animate="animate" style={{ offsetPath: "path('M 640 300 C 700 300, 700 450, 760 450')" }} />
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
  // Updated total sections to 7 to accommodate the new Features slide
  const totalSections = 7; 
  const [isLoaded, setIsLoaded] = useState(false);

  useEffect(() => {
    if (!canvasRef.current) return;
    const container = canvasRef.current;

    const scene = new THREE.Scene();
    
    const camera = new THREE.PerspectiveCamera(60, window.innerWidth / window.innerHeight, 0.1, 1000);
    camera.position.set(0, 0, 30); 

    const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.domElement.setAttribute('role', 'img');
    renderer.domElement.setAttribute('aria-label', 'Interactive 3D particle background forming shapes related to the slide content.');
    container.appendChild(renderer.domElement);

    let animationFrameId;
    let particles, geometry, posAttribute, posArray, shapes, maxParticles;
    const clock = new THREE.Clock();
    let scrollProgress = 0;

    const unsubscribeScroll = scrollYProgress.on("change", (latest) => {
      scrollProgress = latest;
    });

    async function initParticles() {
      const shape0 = getParticleShapeText("RESHUB");
      const shape1 = await getParticleShapeIcon(Warning); // Problem
      const shape2 = await getParticleShapeIcon(FolderLock); // True Isolation
      const shape3 = await getParticleShapeIcon(ListChecks); // Project Features
      const shape4 = await getParticleShapeIcon(ShareNetwork); // Architecture
      const shape5 = await getParticleShapeIcon(Cube); // Tech Stack
      const shape6 = getParticleShapeText("THANK YOU");

      shapes = [shape0, shape1, shape2, shape3, shape4, shape5, shape6];

      maxParticles = 0;
      shapes.forEach(shape => { if (shape.length / 3 > maxParticles) maxParticles = shape.length / 3; });
      maxParticles = Math.max(maxParticles, 12000); 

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
      
      const material = new THREE.PointsMaterial({
        size: 0.25, 
        color: 0x00f0ff,
        transparent: true,
        opacity: 1.0, 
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
        targetPosX = easedPhase * offsetRight; // 0 to 1
      } else if (targetIndexFloat >= 1 && targetIndexFloat < totalSections - 2) {
        targetPosX = offsetRight; // 1, 2, 3, 4 are offset to right
      } else if (targetIndexFloat >= totalSections - 2) {
        // transitioning from 5 to 6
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
        const noiseFactor = isSettled ? 0 : 0.5;
        
        const noiseX = Math.sin(clock.elapsedTime * 2 + i) * noiseFactor;
        const noiseY = Math.cos(clock.elapsedTime * 2 + i) * noiseFactor;
        const noiseZ = Math.sin(clock.elapsedTime * 3 + i) * noiseFactor;

        posArray[i] += ((targetX + noiseX) - posArray[i]) * (dt * 8);
        posArray[i+1] += ((targetY + noiseY) - posArray[i+1]) * (dt * 8);
        posArray[i+2] += ((targetZ + noiseZ) - posArray[i+2]) * (dt * 8);
      }

      posAttribute.needsUpdate = true;

      particles.rotation.y = Math.sin(clock.elapsedTime * 0.5) * 0.05;
      particles.rotation.x = Math.cos(clock.elapsedTime * 0.3) * 0.02;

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
  }, []);

  return (
    <>
      <div className="pres-scroll-indicator">
        <span>Scroll</span>
        <i className="ri-arrow-down-line" aria-hidden="true"></i>
      </div>

      <div ref={canvasRef} className="pres-bg-canvas" />
      <div className="pres-scrim" style={{ pointerEvents: 'none' }} />

      {!isLoaded && (
        <div style={{ position: 'fixed', top: '50%', left: '50%', transform: 'translate(-50%, -50%)', zIndex: 100, color: '#00f0ff' }}>
          Loading Engine...
        </div>
      )}

      <div ref={scrollRef} className="pres-scroll-container">
        
        {/* SLIDE 0: TITLE */}
        <ScrollSection scrollYProgress={scrollYProgress} index={0} totalSections={totalSections}>
        </ScrollSection>

        {/* SLIDE 1: BLEED PROBLEM */}
        <ScrollSection scrollYProgress={scrollYProgress} index={1} totalSections={totalSections}>
          <h2 className="pres-heading">The Bleed Problem</h2>
          <div className="pres-feature-grid" style={{ marginTop: '1.5rem', gap: '1rem' }}>
            <div className="pres-feature-card" style={{ padding: '1rem' }}>
              <Warning className="pres-feature-icon" weight="regular" color="#ef4444" aria-hidden="true" />
              <div className="pres-feature-text">
                <h4 style={{ color: '#ef4444', fontSize: '1.1rem' }}>Tangled Context</h4>
                <p style={{ fontSize: '0.9rem' }}>Global AI memory mixes up unrelated projects.</p>
              </div>
            </div>
            <div className="pres-feature-card" style={{ padding: '1rem' }}>
              <Files className="pres-feature-icon" weight="regular" color="#ef4444" aria-hidden="true" />
              <div className="pres-feature-text">
                <h4 style={{ color: '#ef4444', fontSize: '1.1rem' }}>Scattered Assets</h4>
                <p style={{ fontSize: '0.9rem' }}>Notes, files, and tasks scattered across apps.</p>
              </div>
            </div>
            <div className="pres-feature-card" style={{ padding: '1rem' }}>
              <AppWindow className="pres-feature-icon" weight="regular" color="#ef4444" aria-hidden="true" />
              <div className="pres-feature-text">
                <h4 style={{ color: '#ef4444', fontSize: '1.1rem' }}>App Fatigue</h4>
                <p style={{ fontSize: '0.9rem' }}>Constant context switching destroys focus.</p>
              </div>
            </div>
            <div className="pres-feature-card" style={{ padding: '1rem' }}>
              <Robot className="pres-feature-icon" weight="regular" color="#ef4444" aria-hidden="true" />
              <div className="pres-feature-text">
                <h4 style={{ color: '#ef4444', fontSize: '1.1rem' }}>Generic Output</h4>
                <p style={{ fontSize: '0.9rem' }}>Standard AIs lack niche, project-specific depth.</p>
              </div>
            </div>
            <div className="pres-feature-card" style={{ padding: '1rem' }}>
              <Lightbulb className="pres-feature-icon" weight="regular" color="#ef4444" aria-hidden="true" />
              <div className="pres-feature-text">
                <h4 style={{ color: '#ef4444', fontSize: '1.1rem' }}>Lost Ideas</h4>
                <p style={{ fontSize: '0.9rem' }}>Fleeting thoughts vanish without a scoped workspace.</p>
              </div>
            </div>
            <div className="pres-feature-card" style={{ padding: '1rem' }}>
              <FileText className="pres-feature-icon" weight="regular" color="#ef4444" aria-hidden="true" />
              <div className="pres-feature-text">
                <h4 style={{ color: '#ef4444', fontSize: '1.1rem' }}>Tedious Formatting</h4>
                <p style={{ fontSize: '0.9rem' }}>Hours wasted collating chat logs into documents.</p>
              </div>
            </div>
          </div>
        </ScrollSection>

        {/* SLIDE 2: TRUE ISOLATION (Restored to original philosophical features) */}
        <ScrollSection scrollYProgress={scrollYProgress} index={2} totalSections={totalSections}>
          <h2 className="pres-heading">True Isolation</h2>
          <div className="pres-feature-grid">
            <div className="pres-feature-card">
              <FolderLock className="pres-feature-icon" weight="regular" aria-hidden="true" />
              <div className="pres-feature-text">
                <h4>Agentic Folders</h4>
                <p>Absolute boundaries for every single project.</p>
              </div>
            </div>
            <div className="pres-feature-card">
              <Database className="pres-feature-icon" weight="regular" aria-hidden="true" />
              <div className="pres-feature-text">
                <h4>Scored RAG</h4>
                <p>AI strictly queries data uploaded to that specific folder.</p>
              </div>
            </div>
            <div className="pres-feature-card">
              <CheckCircle className="pres-feature-icon" weight="regular" aria-hidden="true" />
              <div className="pres-feature-text">
                <h4>Scoped Tasks</h4>
                <p>To-do lists integrated securely into the workspace.</p>
              </div>
            </div>
            <div className="pres-feature-card">
              <Brain className="pres-feature-icon" weight="regular" aria-hidden="true" />
              <div className="pres-feature-text">
                <h4>Soul Memory</h4>
                <p>The AI distills background preferences automatically.</p>
              </div>
            </div>
          </div>
        </ScrollSection>

        <ScrollSection scrollYProgress={scrollYProgress} index={3} totalSections={totalSections}>
          <h2 className="pres-heading">Workspace Features</h2>
          <div className="pres-tech-grid" style={{ gridTemplateColumns: 'repeat(3, 1fr)', gap: '1.5rem', marginTop: '2rem' }}>
            <div className="pres-tech-card" style={{ gap: '0.5rem', padding: '1.2rem' }}>
              <Folders weight="regular" className="pres-tech-icon" color="#9333ea" aria-hidden="true" />
              <div className="pres-tech-name" style={{ textAlign: 'center', fontSize: '1rem' }}>Multiple Project<br/>Handling</div>
            </div>
            <div className="pres-tech-card" style={{ gap: '0.5rem', padding: '1.2rem' }}>
              <ClockCounterClockwise weight="regular" className="pres-tech-icon" color="#3b82f6" aria-hidden="true" />
              <div className="pres-tech-name" style={{ textAlign: 'center', fontSize: '1rem' }}>Sessions &<br/>History</div>
            </div>
            <div className="pres-tech-card" style={{ gap: '0.5rem', padding: '1.2rem' }}>
              <ListChecks weight="regular" className="pres-tech-icon" color="#00f0ff" aria-hidden="true" />
              <div className="pres-tech-name" style={{ textAlign: 'center', fontSize: '1rem' }}>Automated<br/>To-Do Lists</div>
            </div>
            <div className="pres-tech-card" style={{ gap: '0.5rem', padding: '1.2rem' }}>
              <Notepad weight="regular" className="pres-tech-icon" color="#61dafb" aria-hidden="true" />
              <div className="pres-tech-name" style={{ textAlign: 'center', fontSize: '1rem' }}>Integrated<br/>Notes</div>
            </div>
            <div className="pres-tech-card" style={{ gap: '0.5rem', padding: '1.2rem' }}>
              <DownloadSimple weight="regular" className="pres-tech-icon" color="#f28b25" aria-hidden="true" />
              <div className="pres-tech-name" style={{ textAlign: 'center', fontSize: '1rem' }}>Generating<br/>Summaries</div>
            </div>
            <div className="pres-tech-card" style={{ gap: '0.5rem', padding: '1.2rem' }}>
              <Robot weight="regular" className="pres-tech-icon" color="#009688" aria-hidden="true" />
              <div className="pres-tech-name" style={{ textAlign: 'center', fontSize: '1rem' }}>Personalized<br/>RAG Q&A</div>
            </div>
          </div>
        </ScrollSection>

        {/* SLIDE 4: ARCHITECTURE */}
        <ScrollSection scrollYProgress={scrollYProgress} index={4} totalSections={totalSections} fullWidth={true}>
          <h2 className="pres-heading" style={{ textAlign: 'center', marginBottom: '0' }}>Agent Architecture</h2>
          <AnimatedWorkflow />
        </ScrollSection>

        {/* SLIDE 5: TECH STACK */}
        <ScrollSection scrollYProgress={scrollYProgress} index={5} totalSections={totalSections}>
          <h2 className="pres-heading">The Tech Stack</h2>
          <div className="pres-tech-grid" style={{ gridTemplateColumns: 'repeat(3, 1fr)', gap: '1.5rem', marginTop: '2rem' }}>
            <div className="pres-tech-card" style={{ gap: '0.5rem', padding: '1.2rem' }}>
              <Atom weight="regular" className="pres-tech-icon" color="#61dafb" aria-hidden="true" />
              <div className="pres-tech-name" style={{ textAlign: 'center', fontSize: '1rem' }}>React + Vite</div>
            </div>
            <div className="pres-tech-card" style={{ gap: '0.5rem', padding: '1.2rem' }}>
              <Cube weight="regular" className="pres-tech-icon" color="#00f0ff" aria-hidden="true" />
              <div className="pres-tech-name" style={{ textAlign: 'center', fontSize: '1rem' }}>Three.js</div>
            </div>
            <div className="pres-tech-card" style={{ gap: '0.5rem', padding: '1.2rem' }}>
              <Lightning weight="regular" className="pres-tech-icon" color="#009688" aria-hidden="true" />
              <div className="pres-tech-name" style={{ textAlign: 'center', fontSize: '1rem' }}>FastAPI</div>
            </div>
            <div className="pres-tech-card" style={{ gap: '0.5rem', padding: '1.2rem' }}>
              <ShareNetwork weight="regular" className="pres-tech-icon" color="#f28b25" aria-hidden="true" />
              <div className="pres-tech-name" style={{ textAlign: 'center', fontSize: '1rem' }}>LangGraph</div>
            </div>
            <div className="pres-tech-card" style={{ gap: '0.5rem', padding: '1.2rem' }}>
              <Cpu weight="regular" className="pres-tech-icon" color="#ffffff" aria-hidden="true" />
              <div className="pres-tech-name" style={{ textAlign: 'center', fontSize: '1rem' }}>Groq API</div>
            </div>
            <div className="pres-tech-card" style={{ gap: '0.5rem', padding: '1.2rem' }}>
              <Database weight="regular" className="pres-tech-icon" color="#f58220" aria-hidden="true" />
              <div className="pres-tech-name" style={{ textAlign: 'center', fontSize: '1rem' }}>ChromaDB</div>
            </div>
            <div className="pres-tech-card" style={{ gap: '0.5rem', padding: '1.2rem' }}>
              <Fire weight="regular" className="pres-tech-icon" color="#ffca28" aria-hidden="true" />
              <div className="pres-tech-name" style={{ textAlign: 'center', fontSize: '1rem' }}>Firebase Auth</div>
            </div>
          </div>
        </ScrollSection>

        {/* SLIDE 6: THANK YOU */}
        <ScrollSection scrollYProgress={scrollYProgress} index={6} totalSections={totalSections}>
        </ScrollSection>

      </div>
    </>
  );
}
