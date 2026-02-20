import React, { useState, useEffect } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  Zap, ArrowLeft, ArrowRight, Sparkles, FileText, Music, Video,
  Loader2, CheckCircle, RefreshCw, Play, Volume2
} from 'lucide-react';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Textarea } from '../components/ui/textarea';
import { Label } from '../components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import { Progress } from '../components/ui/progress';
import { useAuth } from '../contexts/AuthContext';
import axios from 'axios';
import { toast } from 'sonner';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const CreateProject = () => {
  const navigate = useNavigate();
  const { getAuthHeader, isAuthenticated, loading: authLoading } = useAuth();
  
  const [step, setStep] = useState(1);
  const [loading, setLoading] = useState(false);
  
  // Form state
  const [title, setTitle] = useState('');
  const [prompt, setPrompt] = useState('');
  const [videoType, setVideoType] = useState('standard');
  
  // Generation state
  const [projectId, setProjectId] = useState(null);
  const [script, setScript] = useState('');
  const [voices, setVoices] = useState([]);
  const [selectedVoice, setSelectedVoice] = useState('21m00Tcm4TlvDq8ikWAM');
  const [audioUrl, setAudioUrl] = useState(null);
  const [videoDuration, setVideoDuration] = useState(4);
  const [videoSize, setVideoSize] = useState('1280x720');
  const [generatingVideo, setGeneratingVideo] = useState(false);

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      navigate('/login');
    }
  }, [authLoading, isAuthenticated, navigate]);

  useEffect(() => {
    fetchVoices();
  }, []);

  const fetchVoices = async () => {
    try {
      const response = await axios.get(`${API}/ai/voices`, {
        headers: getAuthHeader(),
        withCredentials: true
      });
      setVoices(response.data.voices || []);
    } catch (error) {
      console.error('Error fetching voices:', error);
    }
  };

  const handleCreateProject = async () => {
    if (!title || !prompt) {
      toast.error('Por favor completa todos los campos');
      return;
    }

    setLoading(true);
    try {
      const response = await axios.post(`${API}/projects/`, 
        { title, prompt, video_type: videoType },
        { headers: getAuthHeader(), withCredentials: true }
      );
      setProjectId(response.data.project_id);
      toast.success('Proyecto creado');
      setStep(2);
    } catch (error) {
      toast.error('Error al crear proyecto');
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateScript = async () => {
    setLoading(true);
    try {
      const response = await axios.post(`${API}/ai/generate-script`,
        { project_id: projectId, prompt },
        { headers: getAuthHeader(), withCredentials: true }
      );
      setScript(response.data.script);
      toast.success('Script generado por 77 agentes');
      setStep(3);
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Error al generar script');
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateAudio = async () => {
    if (!script) {
      toast.error('Primero genera un script');
      return;
    }

    setLoading(true);
    try {
      // Extract narration from script
      const narrationMatch = script.match(/\[NARRATION\]([\s\S]*?)(?=\[|$)/g);
      const narrationText = narrationMatch 
        ? narrationMatch.map(n => n.replace('[NARRATION]', '').trim()).join(' ')
        : script.substring(0, 500);

      const response = await axios.post(`${API}/ai/generate-audio`,
        { project_id: projectId, text: narrationText, voice_id: selectedVoice },
        { headers: getAuthHeader(), withCredentials: true }
      );
      setAudioUrl(response.data.audio_url);
      toast.success('Audio generado');
      setStep(4);
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Error al generar audio');
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateVideo = async () => {
    setGeneratingVideo(true);
    try {
      // Extract scene descriptions for video prompt
      const sceneMatch = script.match(/\[SCENE\]([\s\S]*?)(?=\[|$)/g);
      const videoPrompt = sceneMatch 
        ? sceneMatch.map(s => s.replace('[SCENE]', '').trim()).join('. ')
        : prompt;

      await axios.post(`${API}/ai/generate-video`,
        { 
          project_id: projectId, 
          prompt: videoPrompt,
          duration: videoDuration,
          size: videoSize
        },
        { headers: getAuthHeader(), withCredentials: true }
      );
      
      toast.success('Video en generación. Esto puede tomar varios minutos.');
      navigate(`/project/${projectId}`);
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Error al iniciar generación');
      setGeneratingVideo(false);
    }
  };

  const steps = [
    { num: 1, title: 'Tu Idea', icon: <Sparkles className="w-5 h-5" /> },
    { num: 2, title: 'Script', icon: <FileText className="w-5 h-5" /> },
    { num: 3, title: 'Audio', icon: <Music className="w-5 h-5" /> },
    { num: 4, title: 'Video', icon: <Video className="w-5 h-5" /> }
  ];

  return (
    <div className="min-h-screen bg-black">
      {/* Header */}
      <header className="glass border-b border-white/5 px-6 py-4">
        <div className="max-w-5xl mx-auto flex items-center justify-between">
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
              <span className="text-lg font-semibold text-white">Crear Video</span>
            </div>
          </div>
          
          {/* Progress Steps */}
          <div className="hidden md:flex items-center gap-2">
            {steps.map((s, i) => (
              <React.Fragment key={s.num}>
                <div className={`flex items-center gap-2 px-3 py-1.5 rounded-lg transition-colors
                  ${step >= s.num ? 'bg-blue-500/20 text-blue-400' : 'text-zinc-500'}`}
                >
                  {step > s.num ? (
                    <CheckCircle className="w-4 h-4 text-green-400" />
                  ) : (
                    s.icon
                  )}
                  <span className="text-sm font-medium">{s.title}</span>
                </div>
                {i < steps.length - 1 && (
                  <div className={`w-8 h-px ${step > s.num ? 'bg-blue-400' : 'bg-zinc-700'}`} />
                )}
              </React.Fragment>
            ))}
          </div>
        </div>
      </header>

      {/* Content */}
      <main className="max-w-3xl mx-auto px-6 py-12">
        <AnimatePresence mode="wait">
          {/* Step 1: Idea */}
          {step === 1 && (
            <motion.div
              key="step1"
              initial={{ opacity: 0, x: 20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -20 }}
              className="space-y-8"
            >
              <div className="text-center">
                <h1 className="text-3xl font-bold text-white mb-2">¿Qué video quieres crear?</h1>
                <p className="text-zinc-400">Describe tu idea y los 77 agentes harán el resto</p>
              </div>

              <div className="card-dark space-y-6">
                <div className="space-y-2">
                  <Label className="text-zinc-400">Título del proyecto</Label>
                  <Input
                    placeholder="Ej: Mi primer video viral"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    className="input-dark"
                    data-testid="title-input"
                  />
                </div>

                <div className="space-y-2">
                  <Label className="text-zinc-400">Describe tu video</Label>
                  <Textarea
                    placeholder="Describe en detalle qué quieres ver en tu video. Por ejemplo: Un gato tocando el piano en un club de jazz, con luces de neón y ambiente retro..."
                    value={prompt}
                    onChange={(e) => setPrompt(e.target.value)}
                    className="input-dark min-h-[150px]"
                    data-testid="prompt-input"
                  />
                </div>

                <div className="space-y-2">
                  <Label className="text-zinc-400">Tipo de video</Label>
                  <Select value={videoType} onValueChange={setVideoType}>
                    <SelectTrigger className="input-dark" data-testid="video-type-select">
                      <SelectValue placeholder="Selecciona tipo" />
                    </SelectTrigger>
                    <SelectContent className="bg-zinc-900 border-zinc-800">
                      <SelectItem value="standard">Video Estándar</SelectItem>
                      <SelectItem value="narration">Video con Narración</SelectItem>
                      <SelectItem value="music">Video Musical</SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                <Button
                  onClick={handleCreateProject}
                  disabled={loading || !title || !prompt}
                  className="w-full btn-primary h-12"
                  data-testid="create-project-btn"
                >
                  {loading ? (
                    <Loader2 className="w-5 h-5 animate-spin" />
                  ) : (
                    <>
                      Continuar
                      <ArrowRight className="w-5 h-5 ml-2" />
                    </>
                  )}
                </Button>
              </div>
            </motion.div>
          )}

          {/* Step 2: Script Generation */}
          {step === 2 && (
            <motion.div
              key="step2"
              initial={{ opacity: 0, x: 20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -20 }}
              className="space-y-8"
            >
              <div className="text-center">
                <h1 className="text-3xl font-bold text-white mb-2">Generando Script</h1>
                <p className="text-zinc-400">GPT-5.2 está creando el guión perfecto</p>
              </div>

              <div className="card-dark space-y-6">
                <div className="p-4 bg-zinc-800/50 rounded-lg">
                  <div className="text-sm text-zinc-400 mb-2">Tu idea:</div>
                  <p className="text-white">{prompt}</p>
                </div>

                {script ? (
                  <div className="space-y-4">
                    <div className="flex items-center justify-between">
                      <Label className="text-zinc-400">Script generado</Label>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={handleGenerateScript}
                        className="text-blue-400"
                        data-testid="regenerate-script-btn"
                      >
                        <RefreshCw className="w-4 h-4 mr-1" />
                        Regenerar
                      </Button>
                    </div>
                    <Textarea
                      value={script}
                      onChange={(e) => setScript(e.target.value)}
                      className="input-dark min-h-[300px] font-mono text-sm"
                      data-testid="script-textarea"
                    />
                    <Button
                      onClick={() => setStep(3)}
                      className="w-full btn-primary h-12"
                      data-testid="continue-to-audio-btn"
                    >
                      Continuar con Audio
                      <ArrowRight className="w-5 h-5 ml-2" />
                    </Button>
                  </div>
                ) : (
                  <Button
                    onClick={handleGenerateScript}
                    disabled={loading}
                    className="w-full btn-primary h-12"
                    data-testid="generate-script-btn"
                  >
                    {loading ? (
                      <>
                        <Loader2 className="w-5 h-5 animate-spin mr-2" />
                        Generando script...
                      </>
                    ) : (
                      <>
                        <Sparkles className="w-5 h-5 mr-2" />
                        Generar Script con IA
                      </>
                    )}
                  </Button>
                )}
              </div>
            </motion.div>
          )}

          {/* Step 3: Audio Generation */}
          {step === 3 && (
            <motion.div
              key="step3"
              initial={{ opacity: 0, x: 20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -20 }}
              className="space-y-8"
            >
              <div className="text-center">
                <h1 className="text-3xl font-bold text-white mb-2">Generando Audio</h1>
                <p className="text-zinc-400">ElevenLabs creará la voz perfecta</p>
              </div>

              <div className="card-dark space-y-6">
                <div className="space-y-2">
                  <Label className="text-zinc-400">Selecciona una voz</Label>
                  <Select value={selectedVoice} onValueChange={setSelectedVoice}>
                    <SelectTrigger className="input-dark" data-testid="voice-select">
                      <SelectValue placeholder="Selecciona voz" />
                    </SelectTrigger>
                    <SelectContent className="bg-zinc-900 border-zinc-800">
                      {voices.map((voice) => (
                        <SelectItem key={voice.voice_id} value={voice.voice_id}>
                          {voice.name} {voice.labels?.accent && `(${voice.labels.accent})`}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>

                {audioUrl ? (
                  <div className="space-y-4">
                    <div className="p-4 bg-zinc-800/50 rounded-lg">
                      <div className="flex items-center gap-3 mb-3">
                        <Volume2 className="w-5 h-5 text-blue-400" />
                        <span className="text-white font-medium">Audio generado</span>
                      </div>
                      <audio 
                        controls 
                        className="w-full"
                        src={`${process.env.REACT_APP_BACKEND_URL}${audioUrl}`}
                        data-testid="audio-player"
                      />
                    </div>
                    <Button
                      onClick={() => setStep(4)}
                      className="w-full btn-primary h-12"
                      data-testid="continue-to-video-btn"
                    >
                      Continuar con Video
                      <ArrowRight className="w-5 h-5 ml-2" />
                    </Button>
                  </div>
                ) : (
                  <Button
                    onClick={handleGenerateAudio}
                    disabled={loading}
                    className="w-full btn-primary h-12"
                    data-testid="generate-audio-btn"
                  >
                    {loading ? (
                      <>
                        <Loader2 className="w-5 h-5 animate-spin mr-2" />
                        Generando audio...
                      </>
                    ) : (
                      <>
                        <Music className="w-5 h-5 mr-2" />
                        Generar Audio con ElevenLabs
                      </>
                    )}
                  </Button>
                )}

                <Button
                  variant="ghost"
                  onClick={() => setStep(4)}
                  className="w-full text-zinc-400"
                  data-testid="skip-audio-btn"
                >
                  Saltar audio y generar solo video
                </Button>
              </div>
            </motion.div>
          )}

          {/* Step 4: Video Generation */}
          {step === 4 && (
            <motion.div
              key="step4"
              initial={{ opacity: 0, x: 20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -20 }}
              className="space-y-8"
            >
              <div className="text-center">
                <h1 className="text-3xl font-bold text-white mb-2">Generar Video</h1>
                <p className="text-zinc-400">Sora 2 creará tu video hiperrealista</p>
              </div>

              <div className="card-dark space-y-6">
                <div className="grid grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <Label className="text-zinc-400">Duración</Label>
                    <Select value={String(videoDuration)} onValueChange={(v) => setVideoDuration(Number(v))}>
                      <SelectTrigger className="input-dark" data-testid="duration-select">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent className="bg-zinc-900 border-zinc-800">
                        <SelectItem value="4">4 segundos</SelectItem>
                        <SelectItem value="8">8 segundos</SelectItem>
                        <SelectItem value="12">12 segundos</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>

                  <div className="space-y-2">
                    <Label className="text-zinc-400">Resolución</Label>
                    <Select value={videoSize} onValueChange={setVideoSize}>
                      <SelectTrigger className="input-dark" data-testid="resolution-select">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent className="bg-zinc-900 border-zinc-800">
                        <SelectItem value="1280x720">HD (1280x720)</SelectItem>
                        <SelectItem value="1792x1024">Wide (1792x1024)</SelectItem>
                        <SelectItem value="1024x1792">Vertical (1024x1792)</SelectItem>
                        <SelectItem value="1024x1024">Square (1024x1024)</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                </div>

                <div className="p-4 bg-blue-500/10 border border-blue-500/20 rounded-lg">
                  <div className="flex items-center gap-2 text-blue-400 mb-2">
                    <Sparkles className="w-5 h-5" />
                    <span className="font-medium">77 Agentes listos</span>
                  </div>
                  <p className="text-sm text-zinc-400">
                    La generación de video puede tomar entre 2-10 minutos dependiendo de la duración seleccionada.
                  </p>
                </div>

                <Button
                  onClick={handleGenerateVideo}
                  disabled={generatingVideo}
                  className="w-full btn-primary h-12 animate-pulse-glow"
                  data-testid="generate-video-btn"
                >
                  {generatingVideo ? (
                    <>
                      <Loader2 className="w-5 h-5 animate-spin mr-2" />
                      Iniciando generación...
                    </>
                  ) : (
                    <>
                      <Play className="w-5 h-5 mr-2" />
                      Generar Video con Sora 2
                    </>
                  )}
                </Button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </main>
    </div>
  );
};

export default CreateProject;
