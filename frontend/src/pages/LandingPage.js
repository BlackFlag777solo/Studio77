import React, { useEffect, useState, useCallback, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import Particles, { initParticlesEngine } from "@tsparticles/react";
import { loadSlim } from "@tsparticles/slim";
import { Zap, Video, Music, Download, Shield, Users, Play, ArrowRight, Sparkles } from 'lucide-react';
import { Button } from '../components/ui/button';
import { useAuth } from '../contexts/AuthContext';

const LandingPage = () => {
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();
  const [init, setInit] = useState(false);
  const [stats, setStats] = useState({ total_users: 0, completed_videos: 0, agents_online: 77 });

  useEffect(() => {
    initParticlesEngine(async (engine) => {
      await loadSlim(engine);
    }).then(() => {
      setInit(true);
    });

    // Fetch stats
    fetch(`${process.env.REACT_APP_BACKEND_URL}/api/stats`)
      .then(res => res.json())
      .then(data => setStats(data))
      .catch(console.error);
  }, []);

  const particlesOptions = useMemo(() => ({
    background: { color: { value: "transparent" } },
    fpsLimit: 60,
    particles: {
      color: { value: ["#3b82f6", "#8b5cf6"] },
      links: {
        color: "#3b82f6",
        distance: 150,
        enable: true,
        opacity: 0.3,
        width: 1
      },
      move: {
        direction: "none",
        enable: true,
        outModes: { default: "bounce" },
        random: true,
        speed: 1,
        straight: false
      },
      number: { density: { enable: true, area: 800 }, value: 77 },
      opacity: { value: 0.6 },
      shape: { type: "circle" },
      size: { value: { min: 1, max: 3 } }
    },
    detectRetina: true
  }), []);

  const features = [
    { icon: <Video className="w-6 h-6" />, title: "Videos Hiperrealistas", desc: "Generación con Sora 2 de OpenAI" },
    { icon: <Music className="w-6 h-6" />, title: "Audio Profesional", desc: "Voces realistas con ElevenLabs" },
    { icon: <Sparkles className="w-6 h-6" />, title: "77 Agentes IA", desc: "Ejército de IAs trabajando juntas" },
    { icon: <Download className="w-6 h-6" />, title: "Descarga Fácil", desc: "Exporta para YouTube, TikTok y más" },
    { icon: <Shield className="w-6 h-6" />, title: "Copyright Libre", desc: "Todo el contenido es 100% tuyo" },
    { icon: <Zap className="w-6 h-6" />, title: "Ultra Rápido", desc: "Genera videos en minutos" }
  ];

  const containerVariants = {
    hidden: { opacity: 0 },
    visible: { opacity: 1, transition: { staggerChildren: 0.1 } }
  };

  const itemVariants = {
    hidden: { opacity: 0, y: 20 },
    visible: { opacity: 1, y: 0, transition: { duration: 0.6 } }
  };

  return (
    <div className="min-h-screen bg-black relative overflow-hidden">
      {/* Particles Background */}
      {init && (
        <Particles
          id="tsparticles"
          options={particlesOptions}
          className="absolute inset-0 z-0"
        />
      )}

      {/* Gradient Overlays */}
      <div className="absolute inset-0 bg-gradient-to-b from-transparent via-black/50 to-black z-10 pointer-events-none" />
      <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[800px] h-[600px] bg-blue-500/20 rounded-full blur-[120px] z-0" />
      <div className="absolute bottom-0 right-0 w-[600px] h-[400px] bg-purple-500/20 rounded-full blur-[100px] z-0" />

      {/* Navigation */}
      <nav className="relative z-20 px-6 py-4">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <motion.div 
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            className="flex items-center gap-3"
          >
            <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-blue-500 to-purple-600 flex items-center justify-center">
              <Zap className="w-6 h-6 text-white" />
            </div>
            <span className="text-xl font-bold text-white font-['Syne']">77 Agents</span>
          </motion.div>
          
          <motion.div 
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            className="flex items-center gap-4"
          >
            {isAuthenticated ? (
              <Button 
                onClick={() => navigate('/dashboard')}
                className="btn-primary"
                data-testid="dashboard-btn"
              >
                Dashboard
              </Button>
            ) : (
              <>
                <Button 
                  variant="ghost" 
                  onClick={() => navigate('/login')}
                  className="text-white hover:text-blue-400 transition-colors"
                  data-testid="login-btn"
                >
                  Iniciar Sesión
                </Button>
                <Button 
                  onClick={() => navigate('/register')}
                  className="btn-primary"
                  data-testid="register-btn"
                >
                  Empezar Gratis
                </Button>
              </>
            )}
          </motion.div>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="relative z-20 px-6 pt-20 pb-32">
        <motion.div 
          className="max-w-7xl mx-auto text-center"
          variants={containerVariants}
          initial="hidden"
          animate="visible"
        >
          {/* Agent Status Badge */}
          <motion.div variants={itemVariants} className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-zinc-900/80 border border-white/10 mb-8">
            <span className="agent-dot" />
            <span className="text-sm text-zinc-400">
              <span className="text-green-400 font-semibold">{stats.agents_online}</span> Agentes IA Online
            </span>
          </motion.div>

          {/* Main Headline */}
          <motion.h1 
            variants={itemVariants}
            className="text-5xl sm:text-6xl lg:text-8xl font-bold mb-6 leading-tight"
          >
            <span className="text-white">Tu Idea.</span>
            <br />
            <span className="text-gradient">77 Agentes IA.</span>
            <br />
            <span className="text-white">Un Video.</span>
          </motion.h1>

          <motion.p 
            variants={itemVariants}
            className="text-lg sm:text-xl text-zinc-400 max-w-2xl mx-auto mb-10"
          >
            Genera videos hiperrealistas con audio profesional en minutos. 
            Sin costos, sin complicaciones. Solo tu creatividad y un ejército de inteligencias artificiales.
          </motion.p>

          {/* CTA Buttons */}
          <motion.div variants={itemVariants} className="flex flex-col sm:flex-row items-center justify-center gap-4 mb-16">
            <Button 
              size="lg"
              onClick={() => navigate(isAuthenticated ? '/create' : '/register')}
              className="btn-primary text-lg px-8 py-4 h-auto group"
              data-testid="cta-create-btn"
            >
              <Play className="w-5 h-5 mr-2" />
              Crear Video Gratis
              <ArrowRight className="w-5 h-5 ml-2 group-hover:translate-x-1 transition-transform" />
            </Button>
            <Button 
              size="lg"
              variant="outline"
              onClick={() => document.getElementById('features').scrollIntoView({ behavior: 'smooth' })}
              className="btn-secondary text-lg px-8 py-4 h-auto"
              data-testid="learn-more-btn"
            >
              Conoce Más
            </Button>
          </motion.div>

          {/* Stats */}
          <motion.div 
            variants={itemVariants}
            className="grid grid-cols-3 gap-8 max-w-xl mx-auto"
          >
            <div className="text-center">
              <div className="text-3xl font-bold text-white">{stats.total_users}+</div>
              <div className="text-sm text-zinc-500">Usuarios</div>
            </div>
            <div className="text-center">
              <div className="text-3xl font-bold text-white">{stats.completed_videos}+</div>
              <div className="text-sm text-zinc-500">Videos Creados</div>
            </div>
            <div className="text-center">
              <div className="text-3xl font-bold text-gradient">77</div>
              <div className="text-sm text-zinc-500">Agentes IA</div>
            </div>
          </motion.div>
        </motion.div>
      </section>

      {/* Features Section */}
      <section id="features" className="relative z-20 px-6 py-24 bg-zinc-950/50">
        <div className="max-w-7xl mx-auto">
          <motion.div 
            className="text-center mb-16"
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
          >
            <h2 className="text-3xl sm:text-4xl lg:text-5xl font-bold text-white mb-4">
              Todo lo que necesitas
            </h2>
            <p className="text-zinc-400 text-lg max-w-xl mx-auto">
              Una plataforma completa para crear contenido viral
            </p>
          </motion.div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {features.map((feature, index) => (
              <motion.div
                key={index}
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ delay: index * 0.1 }}
                className="card-dark group cursor-pointer"
                data-testid={`feature-card-${index}`}
              >
                <div className="w-12 h-12 rounded-lg bg-blue-500/10 flex items-center justify-center text-blue-400 mb-4 group-hover:bg-blue-500/20 transition-colors">
                  {feature.icon}
                </div>
                <h3 className="text-xl font-semibold text-white mb-2">{feature.title}</h3>
                <p className="text-zinc-400">{feature.desc}</p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section className="relative z-20 px-6 py-24">
        <div className="max-w-7xl mx-auto">
          <motion.div 
            className="text-center mb-16"
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
          >
            <h2 className="text-3xl sm:text-4xl lg:text-5xl font-bold text-white mb-4">
              Cómo Funciona
            </h2>
            <p className="text-zinc-400 text-lg">
              3 pasos simples para tu próximo video viral
            </p>
          </motion.div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
            {[
              { step: "01", title: "Escribe tu idea", desc: "Describe el video que imaginas. Nuestros agentes IA entienden tu visión." },
              { step: "02", title: "Los 77 agentes trabajan", desc: "Script, audio, video - todo se genera simultáneamente a gran velocidad." },
              { step: "03", title: "Descarga y comparte", desc: "Obtén tu video en alta calidad, listo para YouTube, TikTok y más." }
            ].map((item, index) => (
              <motion.div
                key={index}
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ delay: index * 0.15 }}
                className="relative"
                data-testid={`step-${index + 1}`}
              >
                <div className="text-7xl font-bold text-zinc-800 mb-4">{item.step}</div>
                <h3 className="text-xl font-semibold text-white mb-2">{item.title}</h3>
                <p className="text-zinc-400">{item.desc}</p>
                {index < 2 && (
                  <div className="hidden md:block absolute top-8 right-0 translate-x-1/2">
                    <ArrowRight className="w-8 h-8 text-zinc-700" />
                  </div>
                )}
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="relative z-20 px-6 py-24">
        <motion.div 
          className="max-w-4xl mx-auto text-center glass-card rounded-2xl p-12"
          initial={{ opacity: 0, scale: 0.95 }}
          whileInView={{ opacity: 1, scale: 1 }}
          viewport={{ once: true }}
        >
          <h2 className="text-3xl sm:text-4xl font-bold text-white mb-4">
            Empieza a crear hoy
          </h2>
          <p className="text-zinc-400 text-lg mb-8">
            Sin tarjeta de crédito. Sin límites. 100% gratis.
          </p>
          <Button 
            size="lg"
            onClick={() => navigate(isAuthenticated ? '/create' : '/register')}
            className="btn-primary text-lg px-10 py-4 h-auto"
            data-testid="cta-bottom-btn"
          >
            Comenzar Ahora
            <ArrowRight className="w-5 h-5 ml-2" />
          </Button>
        </motion.div>
      </section>

      {/* Footer */}
      <footer className="relative z-20 px-6 py-12 border-t border-white/5">
        <div className="max-w-7xl mx-auto">
          {/* Creator Signature */}
          <div className="text-center mb-8">
            <div className="inline-flex items-center gap-3 px-6 py-3 rounded-xl bg-gradient-to-r from-blue-500/10 to-purple-500/10 border border-white/10 mb-4">
              <span className="text-2xl">🏴‍☠️</span>
              <div className="text-left">
                <div className="text-xs text-zinc-500 uppercase tracking-wider">Visionario y Creador</div>
                <div className="text-lg font-bold text-gradient font-['Syne']">CARBI DESIGNS</div>
              </div>
            </div>
            <div className="text-sm font-semibold text-white tracking-widest uppercase">
              BLACK FLAG MISSION
            </div>
          </div>
          
          <div className="flex flex-col md:flex-row items-center justify-between gap-4 pt-6 border-t border-white/5">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-500 to-purple-600 flex items-center justify-center">
                <Zap className="w-4 h-4 text-white" />
              </div>
              <span className="text-sm text-zinc-500">2025 77 Agents. Powered by AI.</span>
            </div>
            <div className="flex items-center gap-6">
              <a href="#" className="text-sm text-zinc-500 hover:text-white transition-colors">Términos</a>
              <a href="#" className="text-sm text-zinc-500 hover:text-white transition-colors">Privacidad</a>
              <a href="#" className="text-sm text-zinc-500 hover:text-white transition-colors">Contacto</a>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
};

export default LandingPage;
