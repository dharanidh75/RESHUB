import React, { useEffect, useRef, useState } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { motion, useScroll, useTransform } from 'framer-motion';
import * as THREE from 'three';
import { 
  FolderLock, 
  Brain, 
  Files, 
  CheckCircle, 
  Path, 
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
  Fire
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
  ctx.font = '900 160px Inter, sans-serif'; // Bigger font
  ctx.fillText(text, 512, 256);
  
  const imgData = ctx.getImageData(0, 0, 1024, 512);
  const data = imgData.data;
  
  const positions = [];
  for (let y = 0; y < 512; y += 3) { // Denser sampling
    for (let x = 0; x < 1024; x += 3) {
      const i = (y * 1024 + x) * 4;
      if (data[i] > 128) {
        // Flat Z for crisp text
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
      ctx.drawImage(img, 106, 106, 300, 300); // Center the 300x300 icon
      
      const imgData = ctx.getImageData(0, 0, 512, 512).data;
      const positions = [];
      for (let y = 0; y < 512; y += 3) {
        for (let x = 0; x < 512; x += 3) {
          const i = (y * 512 + x) * 4;
          if (imgData[i] > 100) { 
            // Flat Z for crisp icon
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

export default function Presentation() {
  const canvasRef = useRef(null);
  const scrollRef = useRef(null);
  
  const { scrollYProgress } = useScroll({ container: scrollRef });
  const totalSections = 6; 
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
      const shape1 = await getParticleShapeIcon(Warning); 
      const shape2 = await getParticleShapeIcon(FolderLock); 
      const shape3 = await getParticleShapeIcon(TreeStructure); 
      const shape4 = await getParticleShapeIcon(Cube); 
      const shape5 = getParticleShapeText("THANK YOU");

      shapes = [shape0, shape1, shape2, shape3, shape4, shape5];

      maxParticles = 0;
      shapes.forEach(shape => { if (shape.length / 3 > maxParticles) maxParticles = shape.length / 3; });
      maxParticles = Math.max(maxParticles, 12000); // Ensure plenty of particles for solidity

      // Pad all shapes by duplicating existing points (NO random noise)
      // This makes the shapes dense and solid, eliminating the "smoaky sand" look.
      shapes.forEach(shape => {
        const originalLen = shape.length;
        if (originalLen === 0) return;
        
        let i = 0;
        while (shape.length < maxParticles * 3) {
          // Duplicate the point, adding a microscopic jitter so they don't perfectly overlap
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
      
      // Much larger size and full opacity to look like solid text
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

      // Calculate smooth easing for transition phase
      // This makes the particles "snap" into place more satisfyingly
      const easedPhase = transitionPhase < 0.5 
        ? 2 * transitionPhase * transitionPhase 
        : 1 - Math.pow(-2 * transitionPhase + 2, 2) / 2;

      const offsetRight = window.innerWidth > 768 ? 14 : 0;
      
      let targetPosX = 0;
      if (targetIndexFloat < 1) {
        targetPosX = easedPhase * offsetRight;
      } else if (targetIndexFloat >= 1 && targetIndexFloat < 4) {
        targetPosX = offsetRight;
      } else if (targetIndexFloat >= 4) {
        targetPosX = offsetRight - ((targetIndexFloat - 4) * offsetRight);
      }
      
      particles.position.x += (targetPosX - particles.position.x) * (dt * 5);

      const currentShape = shapes[targetIndex];
      const nextShape = shapes[nextIndex];

      for (let i = 0; i < maxParticles * 3; i += 3) {
        const targetX = currentShape[i] + (nextShape[i] - currentShape[i]) * easedPhase;
        const targetY = currentShape[i+1] + (nextShape[i+1] - currentShape[i+1]) * easedPhase;
        const targetZ = currentShape[i+2] + (nextShape[i+2] - currentShape[i+2]) * easedPhase;
        
        // Only apply noise during the transition, keep it perfectly still when settled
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

      // Very subtle floating rotation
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
        
        <ScrollSection scrollYProgress={scrollYProgress} index={0} totalSections={totalSections}>
          {/* Empty to let the 3D particles be the title */}
        </ScrollSection>

        <ScrollSection scrollYProgress={scrollYProgress} index={1} totalSections={totalSections}>
          <h2 className="pres-heading">The Bleed Problem</h2>
          <div className="pres-feature-grid" style={{ marginTop: '3rem' }}>
            <div className="pres-feature-card">
              <Path className="pres-feature-icon" weight="regular" color="#ef4444" aria-hidden="true" />
              <div className="pres-feature-text">
                <h4 style={{ color: '#ef4444' }}>Tangled Context</h4>
                <p>Global AI memory mixes up unrelated projects.</p>
              </div>
            </div>
            <div className="pres-feature-card">
              <Files className="pres-feature-icon" weight="regular" color="#ef4444" aria-hidden="true" />
              <div className="pres-feature-text">
                <h4 style={{ color: '#ef4444' }}>Messy Assets</h4>
                <p>Notes, files, and tasks scattered randomly.</p>
              </div>
            </div>
          </div>
        </ScrollSection>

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

        <ScrollSection scrollYProgress={scrollYProgress} index={3} totalSections={totalSections} fullWidth={true}>
          <h2 className="pres-heading" style={{ textAlign: 'center' }}>Agent Architecture</h2>
          <div className="pres-diagram" style={{ justifyContent: 'center' }}>
            <div className="pres-node">
              <Brain weight="regular" className="pres-node-icon" aria-hidden="true" />
              <div className="pres-node-title">Memory</div>
              <div className="pres-node-desc">Distills context</div>
            </div>
            
            <TreeStructure weight="bold" className="pres-arrow" aria-hidden="true" />
            
            <div className="pres-diagram-stack">
              <div className="pres-node" style={{ width: '220px' }}>
                <Path weight="regular" className="pres-node-icon" aria-hidden="true" />
                <div className="pres-node-title">Classifier</div>
                <div className="pres-node-desc">Routes User Intent</div>
              </div>
            </div>

            <TreeStructure weight="bold" className="pres-arrow" aria-hidden="true" />

            <div className="pres-diagram-stack">
              <div className="pres-node">
                <Wrench weight="regular" className="pres-node-icon" aria-hidden="true" />
                <div className="pres-node-title">Executor</div>
                <div className="pres-node-desc">DB Tools</div>
              </div>
              <div className="pres-node">
                <Globe weight="regular" className="pres-node-icon" aria-hidden="true" />
                <div className="pres-node-title">Search</div>
                <div className="pres-node-desc">DuckDuckGo</div>
              </div>
              <div className="pres-node">
                <Lightning weight="regular" className="pres-node-icon" aria-hidden="true" />
                <div className="pres-node-title">Generator</div>
                <div className="pres-node-desc">Streams Response</div>
              </div>
            </div>
          </div>
        </ScrollSection>

        <ScrollSection scrollYProgress={scrollYProgress} index={4} totalSections={totalSections} fullWidth={true}>
          <h2 className="pres-heading" style={{ textAlign: 'center' }}>The Tech Stack</h2>
          <div className="pres-tech-grid">
            <div className="pres-tech-card">
              <Atom weight="regular" className="pres-tech-icon" color="#61dafb" aria-hidden="true" />
              <div className="pres-tech-name">React + Vite</div>
            </div>
            <div className="pres-tech-card">
              <Cube weight="regular" className="pres-tech-icon" color="#00f0ff" aria-hidden="true" />
              <div className="pres-tech-name">Three.js</div>
            </div>
            <div className="pres-tech-card">
              <Lightning weight="regular" className="pres-tech-icon" color="#009688" aria-hidden="true" />
              <div className="pres-tech-name">FastAPI</div>
            </div>
            <div className="pres-tech-card">
              <ShareNetwork weight="regular" className="pres-tech-icon" color="#f28b25" aria-hidden="true" />
              <div className="pres-tech-name">LangGraph</div>
            </div>
            <div className="pres-tech-card">
              <Cpu weight="regular" className="pres-tech-icon" color="#ffffff" aria-hidden="true" />
              <div className="pres-tech-name">Groq API</div>
            </div>
            <div className="pres-tech-card">
              <Database weight="regular" className="pres-tech-icon" color="#f58220" aria-hidden="true" />
              <div className="pres-tech-name">ChromaDB</div>
            </div>
            <div className="pres-tech-card">
              <Fire weight="regular" className="pres-tech-icon" color="#ffca28" aria-hidden="true" />
              <div className="pres-tech-name">Firebase Auth</div>
            </div>
          </div>
        </ScrollSection>

        <ScrollSection scrollYProgress={scrollYProgress} index={5} totalSections={totalSections}>
           {/* Empty to let the 3D particles be the title */}
        </ScrollSection>

      </div>
    </>
  );
}
