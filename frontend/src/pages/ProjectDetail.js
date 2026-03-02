import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import { 
  Zap, ArrowLeft, Download, Trash2, Video, Music, 
  FileText, CheckCircle, AlertCircle, Loader2, Shield, Clock,
  Play, ExternalLink, Layers
} from 'lucide-react';
import { Button } from '../components/ui/button';
import { Progress } from '../components/ui/progress';
import { useAuth } from '../contexts/AuthContext';
import axios from 'axios';
import { toast } from 'sonner';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const ProjectDetail = () => {
  const navigate = useNavigate();
  const { projectId } = useParams();
  const { getAuthHeader, isAuthenticated, loading: authLoading } = useAuth();
  
  const [project, setProject] = useState(null);
  const [loading, setLoading] = useState(true);
  const [generationStatus, setGenerationStatus] = useState(null);

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      navigate('/login');
    }
  }, [authLoading, isAuthenticated, navigate]);

  useEffect(() => {
    if (isAuthenticated && projectId) {
      fetchProject();
      
      // Poll for updates if generating
      const interval = setInterval(() => {
        fetchGenerationStatus();
      }, 5000);
      
      return () => clearInterval(interval);
    }
  }, [isAuthenticated, projectId]);

  const fetchProject = async () => {
    try {
      const response = await axios.get(`${API}/projects/${projectId}`, {
        headers: getAuthHeader(),
        withCredentials: true
      });
      setProject(response.data);
      
      if (response.data.status === 'completed') {
        toast.success('¡Video generado exitosamente!');
      }
    } catch (error) {
      console.error('Error fetching project:', error);
      toast.error('Error al cargar proyecto');
    } finally {
      setLoading(false);
    }
  };

  const fetchGenerationStatus = async () => {
    try {
      const response = await axios.get(`${API}/ai/status/${projectId}`, {
        headers: getAuthHeader(),
        withCredentials: true
      });
      setGenerationStatus(response.data);
      
      // Update project if status changed
      if (response.data.status === 'completed' || response.data.status === 'completed_partial' || response.data.status === 'error') {
        fetchProject();
      }
    } catch (error) {
      console.error('Error fetching status:', error);
    }
  };

  const handleDelete = async () => {
    if (!window.confirm('¿Estás seguro de eliminar este proyecto?')) return;
    
    try {
      await axios.delete(`${API}/projects/${projectId}`, {
        headers: getAuthHeader(),
        withCredentials: true
      });
      toast.success('Proyecto eliminado');
      navigate('/dashboard');
    } catch (error) {
      toast.error('Error al eliminar proyecto');
    }
  };

  const handleDownload = (type) => {
    let url;
    let filename;
    
    if (type === 'video' && project.video_url) {
      url = `${process.env.REACT_APP_BACKEND_URL}${project.video_url}`;
      filename = `${project.title.replace(/\s+/g, '_')}_video.mp4`;
    } else if (type === 'audio' && project.audio_url) {
      url = `${process.env.REACT_APP_BACKEND_URL}${project.audio_url}`;
      filename = `${project.title.replace(/\s+/g, '_')}_audio.mp3`;
    }
    
    if (url) {
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      toast.success(`Descargando ${type}...`);
    }
  };

  const formatDuration = (seconds) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    if (mins === 0) return `${secs}s`;
    if (secs === 0) return `${mins}min`;
    return `${mins}min ${secs}s`;
  };

  const getStatusInfo = (status) => {
    const statusMap = {
      draft: { icon: <FileText className="w-5 h-5" />, text: 'Borrador', color: 'text-zinc-400', progress: 10 },
      script_ready: { icon: <FileText className="w-5 h-5" />, text: 'Script Listo', color: 'text-blue-400', progress: 25 },
      audio_ready: { icon: <Music className="w-5 h-5" />, text: 'Audio Listo', color: 'text-blue-400', progress: 40 },
      generating_video: { icon: <Loader2 className="w-5 h-5 animate-spin" />, text: 'Generando Video...', color: 'text-yellow-400', progress: 60 },
      completed: { icon: <CheckCircle className="w-5 h-5" />, text: 'Completado', color: 'text-green-400', progress: 100 },
      completed_partial: { icon: <CheckCircle className="w-5 h-5" />, text: 'Completado (parcial)', color: 'text-yellow-400', progress: 90 },
      error: { icon: <AlertCircle className="w-5 h-5" />, text: 'Error', color: 'text-red-400', progress: 0 }
    };
    return statusMap[status] || statusMap.draft;
  };

  if (loading || authLoading) {
    return (
      <div className="min-h-screen bg-black flex items-center justify-center">
        <Loader2 className="w-8 h-8 text-blue-500 animate-spin" />
      </div>
    );
  }

  if (!project) {
    return (
      <div className="min-h-screen bg-black flex items-center justify-center">
        <div className="text-center">
          <AlertCircle className="w-12 h-12 text-red-400 mx-auto mb-4" />
          <h2 className="text-xl font-semibold text-white mb-2">Proyecto no encontrado</h2>
          <Button onClick={() => navigate('/dashboard')} className="btn-primary">
            Volver al Dashboard
          </Button>
        </div>
      </div>
    );
  }

  const statusInfo = getStatusInfo(project.status);
  const segmentsTotal = generationStatus?.segments_total || project.segments_total || 0;
  const segmentsCompleted = generationStatus?.segments_completed || project.segments_completed || 0;
  const segmentProgress = segmentsTotal > 0 ? (segmentsCompleted / segmentsTotal) * 100 : 0;

  return (
    <div className="min-h-screen bg-black">
      {/* Header */}
      <header className="glass border-b border-white/5 px-6 py-4">
        <div className="max-w-6xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => navigate('/dashboard')}
              className="text-zinc-400 hover:text-white"
              data-testid="back-btn"
            >
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-500 to-purple-600 flex items-center justify-center">
                <Zap className="w-5 h-5 text-white" />
              </div>
              <div>
                <h1 className="text-lg font-semibold text-white">{project.title}</h1>
                <div className={`flex items-center gap-1.5 text-sm ${statusInfo.color}`}>
                  {statusInfo.icon}
                  {statusInfo.text}
                </div>
              </div>
            </div>
          </div>
          
          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="icon"
              onClick={handleDelete}
              className="text-zinc-400 hover:text-red-400"
              data-testid="delete-btn"
            >
              <Trash2 className="w-5 h-5" />
            </Button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-6xl mx-auto px-6 py-8">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Video Preview */}
          <div className="lg:col-span-2 space-y-6">
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              className="video-player-container rounded-xl overflow-hidden"
            >
              <div className="aspect-video bg-zinc-900 relative">
                {project.video_url ? (
                  <video
                    controls
                    className="w-full h-full"
                    src={`${process.env.REACT_APP_BACKEND_URL}${project.video_url}`}
                    data-testid="video-player"
                  />
                ) : project.status === 'generating_video' ? (
                  <div className="absolute inset-0 flex flex-col items-center justify-center p-8">
                    <Loader2 className="w-16 h-16 text-blue-500 animate-spin mb-4" />
                    <h3 className="text-xl font-semibold text-white mb-2">Generando Video...</h3>
                    <p className="text-zinc-400 text-sm mb-6 text-center">
                      {segmentsTotal > 1 
                        ? `Generando ${segmentsTotal} segmentos y concatenando automáticamente`
                        : 'Esto puede tomar varios minutos'}
                    </p>
                    
                    {/* Segment Progress */}
                    {segmentsTotal > 0 && (
                      <div className="w-full max-w-md space-y-3">
                        <div className="flex items-center justify-between text-sm">
                          <span className="text-zinc-400 flex items-center gap-2">
                            <Layers className="w-4 h-4" />
                            Segmentos
                          </span>
                          <span className="text-white font-medium">
                            {segmentsCompleted} / {segmentsTotal}
                          </span>
                        </div>
                        <Progress value={segmentProgress} className="h-3" />
                        
                        {/* Individual Segments */}
                        {generationStatus?.segments && (
                          <div className="flex gap-1 mt-2">
                            {generationStatus.segments.map((seg, i) => (
                              <div
                                key={i}
                                className={`flex-1 h-2 rounded-full transition-colors ${
                                  seg.status === 'completed' ? 'bg-green-500' :
                                  seg.status === 'generating' ? 'bg-blue-500 animate-pulse' :
                                  seg.status === 'error' ? 'bg-red-500' :
                                  'bg-zinc-700'
                                }`}
                                title={`Segmento ${i + 1}: ${seg.status} (${seg.duration}s)`}
                              />
                            ))}
                          </div>
                        )}
                        
                        <p className="text-xs text-zinc-500 text-center mt-2">
                          77 agentes trabajando en paralelo
                        </p>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="absolute inset-0 flex flex-col items-center justify-center">
                    <Video className="w-16 h-16 text-zinc-700 mb-4" />
                    <p className="text-zinc-400">Video no generado aún</p>
                  </div>
                )}

                {/* Copyright Badge */}
                {project.video_url && (
                  <div className="absolute top-4 right-4">
                    <span className="copyright-badge">
                      <Shield className="w-3 h-3" />
                      Copyright Libre
                    </span>
                  </div>
                )}
              </div>
            </motion.div>

            {/* Download Actions */}
            {(project.video_url || project.audio_url) && (
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.1 }}
                className="flex flex-wrap gap-3"
              >
                {project.video_url && (
                  <Button
                    onClick={() => handleDownload('video')}
                    className="btn-primary"
                    data-testid="download-video-btn"
                  >
                    <Download className="w-5 h-5 mr-2" />
                    Descargar Video (MP4)
                  </Button>
                )}
                {project.audio_url && (
                  <Button
                    onClick={() => handleDownload('audio')}
                    className="btn-secondary"
                    data-testid="download-audio-btn"
                  >
                    <Music className="w-5 h-5 mr-2" />
                    Descargar Audio (MP3)
                  </Button>
                )}
              </motion.div>
            )}

            {/* Social Media Section */}
            {(project.status === 'completed' || project.status === 'completed_partial') && (
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.2 }}
                className="card-dark"
              >
                <h3 className="text-lg font-semibold text-white mb-4">Publicar en Redes Sociales</h3>
                <p className="text-zinc-400 text-sm mb-4">
                  Descarga tu video de {formatDuration(project.target_duration || 60)} y súbelo a tus redes. El contenido es 100% tuyo con copyright libre.
                </p>
                <div className="flex flex-wrap gap-3">
                  {[
                    { name: 'YouTube', icon: '📺', url: 'https://youtube.com/upload' },
                    { name: 'TikTok', icon: '🎵', url: 'https://tiktok.com/upload' },
                    { name: 'Instagram', icon: '📸', url: 'https://instagram.com' },
                    { name: 'Facebook', icon: '📘', url: 'https://facebook.com' },
                    { name: 'X', icon: '𝕏', url: 'https://x.com/compose/tweet' }
                  ].map((platform) => (
                    <a
                      key={platform.name}
                      href={platform.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="flex items-center gap-2 px-4 py-2 bg-zinc-800 hover:bg-zinc-700 rounded-lg transition-colors"
                      data-testid={`share-${platform.name.toLowerCase()}`}
                    >
                      <span>{platform.icon}</span>
                      <span className="text-white text-sm">{platform.name}</span>
                      <ExternalLink className="w-3 h-3 text-zinc-500" />
                    </a>
                  ))}
                </div>
              </motion.div>
            )}
          </div>

          {/* Sidebar Info */}
          <div className="space-y-6">
            {/* Project Info */}
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              className="card-dark"
            >
              <h3 className="text-lg font-semibold text-white mb-4">Detalles del Proyecto</h3>
              
              <div className="space-y-4">
                <div>
                  <div className="text-xs text-zinc-500 mb-1">Prompt Original</div>
                  <p className="text-sm text-zinc-300">{project.prompt}</p>
                </div>
                
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <div className="text-xs text-zinc-500 mb-1">Duración</div>
                    <p className="text-lg font-bold text-gradient">
                      {formatDuration(project.target_duration || 60)}
                    </p>
                  </div>
                  <div>
                    <div className="text-xs text-zinc-500 mb-1">Segmentos</div>
                    <p className="text-lg font-bold text-white">
                      {segmentsTotal}
                    </p>
                  </div>
                </div>
                
                <div>
                  <div className="text-xs text-zinc-500 mb-1">Tipo de Video</div>
                  <p className="text-sm text-white capitalize">{project.video_type}</p>
                </div>
                
                <div>
                  <div className="text-xs text-zinc-500 mb-1">Creado</div>
                  <p className="text-sm text-white flex items-center gap-1">
                    <Clock className="w-3 h-3" />
                    {new Date(project.created_at).toLocaleString()}
                  </p>
                </div>

                <div>
                  <div className="text-xs text-zinc-500 mb-2">Progreso General</div>
                  <Progress value={statusInfo.progress} className="mb-2" />
                  <div className={`text-sm flex items-center gap-1.5 ${statusInfo.color}`}>
                    {statusInfo.icon}
                    {statusInfo.text}
                  </div>
                </div>
              </div>
            </motion.div>

            {/* Script Preview */}
            {project.script && (
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.1 }}
                className="card-dark"
              >
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-lg font-semibold text-white">Script</h3>
                  <FileText className="w-5 h-5 text-blue-400" />
                </div>
                <div className="bg-zinc-800/50 rounded-lg p-3 max-h-60 overflow-y-auto">
                  <pre className="text-xs text-zinc-300 whitespace-pre-wrap font-mono">
                    {project.script.substring(0, 800)}
                    {project.script.length > 800 && '...'}
                  </pre>
                </div>
              </motion.div>
            )}

            {/* Audio Preview */}
            {project.audio_url && (
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.2 }}
                className="card-dark"
              >
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-lg font-semibold text-white">Audio</h3>
                  <Music className="w-5 h-5 text-green-400" />
                </div>
                <audio
                  controls
                  className="w-full"
                  src={`${process.env.REACT_APP_BACKEND_URL}${project.audio_url}`}
                  data-testid="audio-preview"
                />
              </motion.div>
            )}
          </div>
        </div>
      </main>
    </div>
  );
};

export default ProjectDetail;
