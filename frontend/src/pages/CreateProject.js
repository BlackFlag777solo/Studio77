import React, { useState, useEffect } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  Zap, ArrowLeft, ArrowRight, Sparkles, FileText, Music, Video,
  Loader2, CheckCircle, RefreshCw, Play, Volume2, Clock
} from 'lucide-react';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Textarea } from '../components/ui/textarea';
import { Label } from '../components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import { Slider } from '../components/ui/slider';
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
  const [targetDuration, setTargetDuration] = useState(60); // Default 1 minute
  const [videoModel, setVideoModel] = useState('sora-2'); // sora-2 or veo-3.1
  
  // Generation state
  const [projectId, setProjectId] = useState(null);
  const [script, setScript] = useState('');
  const [voices, setVoices] = useState([]);
  const [selectedVoice, setSelectedVoice] = useState('es-ES-AlvaroNeural');
  const [audioUrl, setAudioUrl] = useState(null);
  const [videoSize, setVideoSize] = useState('1280x720');
  const [generatingVideo, setGeneratingVideo] = useState(false);
  const [segmentsInfo, setSegmentsInfo] = useState({ total: 0, completed: 0 });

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

  const formatDuration = (seconds) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    if (mins === 0) return `${secs}s`;
    if (secs === 0) return `${mins}min`;
    return `${mins}min ${secs}s`;
  };

  const calculateSegments = (duration) => {
    const clipDuration = videoModel === 'sora-2' ? 12 : 8;
    let remaining = duration;
    let count = 0;
    while (remaining > 0) {
      if (remaining >= clipDuration) {
        count++;
        remaining -= clipDuration;
      } else if (remaining >= 4) {
        count++;
        remaining = 0;
      } else {
        if (count === 0) count = 1;
        break;
      }
    }
    return count;
  };

  const handleCreateProject = async () => {
    if (!title || !prompt) {
      toast.error('Por favor completa todos los campos');
      return;
    }

    setLoading(true);
    try {
      const response = await axios.post(`${API}/projects/`, 
        { title, prompt, video_type: videoType, target_duration: targetDuration, video_model: videoModel },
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
        { project_id: projectId, prompt, target_duration: targetDuration },
        { headers: getAuthHeader(), withCredentials: true }
      );
      setScript(response.data.script);
      setSegmentsInfo({ total: response.data.segments_count, completed: 0 });
      toast.success(`Script generado con ${response.data.segments_count} escenas`);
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
      // Extract all narration from script
      const narrationRegex = /NARRATION:\s*([\s\S]*?)(?=\[SCENE|\[VISUAL|$)/gi;
      const matches = [...script.matchAll(narrationRegex)];
      const narrationText = matches.map(m => m[1].trim()).filter(t => t).join(' ') || script.substring(0, 1000);

      const response = await axios.post(`${API}/ai/generate-audio`,
        { project_id: projectId, text: narrationText, voice: selectedVoice },
        { headers: getAuthHeader(), withCredentials: true }
      );
      setAudioUrl(response.data.audio_url);
      toast.success('Audio generado con Edge TTS (GRATIS)');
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
      const sceneMatch = script.match(/VISUAL:\s*([\s\S]*?)(?=NARRATION:|$|\[SCENE)/gi);
      const videoPrompt = sceneMatch 
        ? sceneMatch.map(s => s.replace(/VISUAL:\s*/i, '').trim()).join('. ')
        : prompt;

      const response = await axios.post(`${API}/ai/generate-video`,
        { 
          project_id: projectId, 
          prompt: videoPrompt,
          target_duration: targetDuration,
          size: videoSize,
          video_model: videoModel
        },
        { headers: getAuthHeader(), withCredentials: true }
      );
      
      setSegmentsInfo({ total: response.data.segments_total, completed: 0 });
      toast.success(`Generando ${response.data.segments_total} segmentos de video (${formatDuration(targetDuration)})`);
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

  const durationPresets = [
    { label: '30s', value: 30 },
    { label: '1 min', value: 60 },
    { label: '2 min', value: 120 },
    { label: '5 min', value: 300 },
    { label: '10 min', value: 600 },
    { label: '15 min', value: 900 }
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

                <div className="space-y-4">
                  <div className="flex items-center justify-between">
                    <Label className="text-zinc-400">Duración del video</Label>
                    <span className="text-lg font-bold text-gradient">
                      {formatDuration(targetDuration)}
                    </span>
                  </div>
                  
                  {/* Duration Presets */}
                  <div className="flex flex-wrap gap-2">
                    {durationPresets.map((preset) => (
                      <button
                        key={preset.value}
                        onClick={() => setTargetDuration(preset.value)}
                        className={`px-4 py-2 rounded-lg text-sm font-medium transition-all
                          ${targetDuration === preset.value 
                            ? 'bg-blue-500 text-white' 
                            : 'bg-zinc-800 text-zinc-400 hover:bg-zinc-700'}`}
                        data-testid={`duration-${preset.value}`}
                      >
                        {preset.label}
                      </button>
                    ))}
                  </div>

                  {/* Custom Slider */}
                  <Slider
                    value={[targetDuration]}
                    onValueChange={(v) => setTargetDuration(v[0])}
                    min={10}
                    max={900}
                    step={10}
                    className="py-4"
                    data-testid="duration-slider"
                  />
                  
                  <div className="flex items-center justify-between text-sm text-zinc-500">
                    <span>10s</span>
                    <span className="flex items-center gap-2">
                      <Clock className="w-4 h-4" />
                      {calculateSegments(targetDuration)} segmentos de video
                    </span>
                    <span>15min</span>
                  </div>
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

                <div className="space-y-2">
                  <Label className="text-zinc-400">Motor de IA para Video</Label>
                  <div className="grid grid-cols-2 gap-3">
                    <button
                      type="button"
                      onClick={() => setVideoModel('sora-2')}
                      className={`p-4 rounded-xl text-left transition-all border ${
                        videoModel === 'sora-2' 
                          ? 'bg-blue-500/20 border-blue-500/50' 
                          : 'bg-zinc-800/50 border-zinc-700 hover:border-zinc-600'
                      }`}
                      data-testid="model-sora"
                    >
                      <div className="font-semibold text-white mb-1">Sora 2</div>
                      <div className="text-xs text-zinc-400">OpenAI • 12s clips • Hiperrealista</div>
                    </button>
                    <button
                      type="button"
                      onClick={() => setVideoModel('veo-3.1')}
                      className={`p-4 rounded-xl text-left transition-all border ${
                        videoModel === 'veo-3.1' 
                          ? 'bg-purple-500/20 border-purple-500/50' 
                          : 'bg-zinc-800/50 border-zinc-700 hover:border-zinc-600'
                      }`}
                      data-testid="model-veo"
                    >
                      <div className="font-semibold text-white mb-1">Veo 3.1</div>
                      <div className="text-xs text-zinc-400">Google • 8s clips • 4K disponible</div>
                    </button>
                  </div>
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
                <p className="text-zinc-400">
                  GPT-5.2 creará {calculateSegments(targetDuration)} escenas para {formatDuration(targetDuration)} de video
                </p>
              </div>

              <div className="card-dark space-y-6">
                <div className="p-4 bg-zinc-800/50 rounded-lg">
                  <div className="text-sm text-zinc-400 mb-2">Tu idea:</div>
                  <p className="text-white">{prompt}</p>
                  <div className="mt-2 flex items-center gap-4 text-sm text-zinc-500">
                    <span className="flex items-center gap-1">
                      <Clock className="w-4 h-4" />
                      {formatDuration(targetDuration)}
                    </span>
                    <span>{calculateSegments(targetDuration)} escenas</span>
                  </div>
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
                      className="input-dark min-h-[400px] font-mono text-sm"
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
                        Generando script con {calculateSegments(targetDuration)} escenas...
                      </>
                    ) : (
                      <>
                        <Sparkles className="w-5 h-5 mr-2" />
                        Generar Script con GPT-5.2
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
                <p className="text-zinc-400">Edge TTS creará la voz perfecta (GRATIS)</p>
              </div>

              <div className="card-dark space-y-6">
                <div className="space-y-2">
                  <Label className="text-zinc-400">Selecciona una voz (GRATIS - Microsoft Neural)</Label>
                  <div className="grid grid-cols-2 gap-2 max-h-64 overflow-y-auto">
                    {voices.map((voice) => (
                      <button
                        key={voice.voice_id}
                        onClick={() => setSelectedVoice(voice.voice_id)}
                        className={`p-3 rounded-lg text-left transition-all
                          ${selectedVoice === voice.voice_id 
                            ? 'bg-green-500/20 border border-green-500/50' 
                            : 'bg-zinc-800 border border-transparent hover:border-zinc-700'}`}
                        data-testid={`voice-${voice.voice_id}`}
                      >
                        <div className="font-medium text-white text-sm">{voice.name}</div>
                        <div className="text-xs text-zinc-400">{voice.description}</div>
                      </button>
                    ))}
                  </div>
                </div>

                {audioUrl ? (
                  <div className="space-y-4">
                    <div className="p-4 bg-zinc-800/50 rounded-lg">
                      <div className="flex items-center gap-3 mb-3">
                        <Volume2 className="w-5 h-5 text-green-400" />
                        <span className="text-white font-medium">Audio HD generado</span>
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
                    className="w-full bg-green-600 hover:bg-green-700 text-white h-12"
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
                        Generar Audio GRATIS (Edge TTS)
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
                <p className="text-zinc-400">
                  Sora 2 creará {calculateSegments(targetDuration)} clips que se concatenarán automáticamente
                </p>
              </div>

              <div className="card-dark space-y-6">
                <div className="p-4 bg-gradient-to-r from-blue-500/10 to-purple-500/10 border border-blue-500/20 rounded-lg">
                  <div className="flex items-center justify-between mb-4">
                    <div className="flex items-center gap-2 text-blue-400">
                      <Sparkles className="w-5 h-5" />
                      <span className="font-medium">Configuración del Video</span>
                    </div>
                    <span className="text-2xl font-bold text-gradient">{formatDuration(targetDuration)}</span>
                  </div>
                  
                  <div className="grid grid-cols-2 gap-4 text-sm">
                    <div>
                      <span className="text-zinc-400">Segmentos:</span>
                      <span className="text-white ml-2">{calculateSegments(targetDuration)} clips</span>
                    </div>
                    <div>
                      <span className="text-zinc-400">Motor:</span>
                      <span className={`ml-2 font-medium ${videoModel === 'sora-2' ? 'text-blue-400' : 'text-purple-400'}`}>
                        {videoModel === 'sora-2' ? 'Sora 2' : 'Veo 3.1'}
                      </span>
                    </div>
                    <div>
                      <span className="text-zinc-400">Clip:</span>
                      <span className="text-white ml-2">{videoModel === 'sora-2' ? '12s' : '8s'} por segmento</span>
                    </div>
                    <div>
                      <span className="text-zinc-400">Audio:</span>
                      <span className="text-white ml-2">{audioUrl ? 'Incluido' : 'Sin audio'}</span>
                    </div>
                  </div>
                </div>

                <div className="space-y-2">
                  <Label className="text-zinc-400">Resolución</Label>
                  <Select value={videoSize} onValueChange={setVideoSize}>
                    <SelectTrigger className="input-dark" data-testid="resolution-select">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent className="bg-zinc-900 border-zinc-800">
                      <SelectItem value="1280x720">HD Horizontal (1280x720)</SelectItem>
                      <SelectItem value="1792x1024">Ultra Wide (1792x1024)</SelectItem>
                      <SelectItem value="1024x1792">Vertical/TikTok (1024x1792)</SelectItem>
                      <SelectItem value="1024x1024">Cuadrado/Instagram (1024x1024)</SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                <div className="p-4 bg-yellow-500/10 border border-yellow-500/20 rounded-lg">
                  <p className="text-sm text-yellow-200">
                    <strong>Tiempo estimado:</strong> {Math.ceil(calculateSegments(targetDuration) * 3)} - {Math.ceil(calculateSegments(targetDuration) * 8)} minutos
                    <br />
                    <span className="text-yellow-300/70">
                      Cada segmento toma 2-8 minutos. Los segmentos se concatenan automáticamente con ffmpeg.
                    </span>
                  </p>
                </div>

                <Button
                  onClick={handleGenerateVideo}
                  disabled={generatingVideo}
                  className={`w-full h-14 text-lg animate-pulse-glow ${
                    videoModel === 'sora-2' ? 'btn-primary' : 'bg-purple-600 hover:bg-purple-700 text-white'
                  }`}
                  data-testid="generate-video-btn"
                >
                  {generatingVideo ? (
                    <>
                      <Loader2 className="w-6 h-6 animate-spin mr-2" />
                      Iniciando generación...
                    </>
                  ) : (
                    <>
                      <Play className="w-6 h-6 mr-2" />
                      Generar {formatDuration(targetDuration)} con {videoModel === 'sora-2' ? 'Sora 2' : 'Veo 3.1'}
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
