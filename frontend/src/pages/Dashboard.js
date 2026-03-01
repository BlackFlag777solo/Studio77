import React, { useEffect, useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { 
  Zap, Plus, Video, Music, FileText, Download, Trash2, 
  Clock, CheckCircle, AlertCircle, Loader2, LogOut, User,
  LayoutGrid, List, Shield
} from 'lucide-react';
import { Button } from '../components/ui/button';
import { useAuth } from '../contexts/AuthContext';
import axios from 'axios';
import { toast } from 'sonner';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const Dashboard = () => {
  const navigate = useNavigate();
  const { user, logout, getAuthHeader, isAuthenticated, loading: authLoading } = useAuth();
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [viewMode, setViewMode] = useState('grid');
  const [stats, setStats] = useState({ agents_online: 77 });

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      navigate('/login');
    }
  }, [authLoading, isAuthenticated, navigate]);

  useEffect(() => {
    if (isAuthenticated) {
      fetchProjects();
      fetchStats();
    }
  }, [isAuthenticated]);

  const fetchProjects = async () => {
    try {
      const response = await axios.get(`${API}/projects/`, {
        headers: getAuthHeader(),
        withCredentials: true
      });
      setProjects(response.data);
    } catch (error) {
      console.error('Error fetching projects:', error);
      toast.error('Error al cargar proyectos');
    } finally {
      setLoading(false);
    }
  };

  const fetchStats = async () => {
    try {
      const response = await axios.get(`${API}/stats`);
      setStats(response.data);
    } catch (error) {
      console.error('Error fetching stats:', error);
    }
  };

  const handleDeleteProject = async (projectId) => {
    if (!window.confirm('¿Estás seguro de eliminar este proyecto?')) return;
    
    try {
      await axios.delete(`${API}/projects/${projectId}`, {
        headers: getAuthHeader(),
        withCredentials: true
      });
      setProjects(projects.filter(p => p.project_id !== projectId));
      toast.success('Proyecto eliminado');
    } catch (error) {
      toast.error('Error al eliminar proyecto');
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate('/');
  };

  const getStatusBadge = (status) => {
    const statusConfig = {
      draft: { icon: <FileText className="w-3 h-3" />, text: 'Borrador', class: 'status-draft' },
      script_ready: { icon: <FileText className="w-3 h-3" />, text: 'Script listo', class: 'status-draft' },
      audio_ready: { icon: <Music className="w-3 h-3" />, text: 'Audio listo', class: 'status-draft' },
      generating_video: { icon: <Loader2 className="w-3 h-3 animate-spin" />, text: 'Generando...', class: 'status-generating' },
      completed: { icon: <CheckCircle className="w-3 h-3" />, text: 'Completado', class: 'status-completed' },
      error: { icon: <AlertCircle className="w-3 h-3" />, text: 'Error', class: 'status-error' }
    };
    
    const config = statusConfig[status] || statusConfig.draft;
    return (
      <span className={`status-badge ${config.class}`}>
        {config.icon}
        {config.text}
      </span>
    );
  };

  if (authLoading) {
    return (
      <div className="min-h-screen bg-black flex items-center justify-center">
        <Loader2 className="w-8 h-8 text-blue-500 animate-spin" />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-black">
      {/* Sidebar */}
      <aside className="fixed left-0 top-0 h-full w-64 glass border-r border-white/5 z-40">
        <div className="p-6">
          {/* Logo */}
          <Link to="/" className="flex items-center gap-3 mb-8">
            <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-blue-500 to-purple-600 flex items-center justify-center">
              <Zap className="w-6 h-6 text-white" />
            </div>
            <span className="text-xl font-bold text-white font-['Syne']">77 Agents</span>
          </Link>

          {/* Agent Status Widget */}
          <div className="glass-card rounded-xl p-4 mb-6" data-testid="agents-status-widget">
            <div className="flex items-center justify-between mb-3">
              <span className="text-sm text-zinc-400">Agentes IA</span>
              <span className="agent-dot" />
            </div>
            <div className="text-3xl font-bold text-white">{stats.agents_online}/77</div>
            <div className="text-xs text-green-400 mt-1">Todos online</div>
          </div>

          {/* Navigation */}
          <nav className="space-y-2">
            <Button
              onClick={() => navigate('/create')}
              className="w-full btn-primary justify-start"
              data-testid="new-project-btn"
            >
              <Plus className="w-5 h-5 mr-2" />
              Nuevo Video
            </Button>
          </nav>
        </div>

        {/* User Section */}
        <div className="absolute bottom-0 left-0 right-0 p-6 border-t border-white/5">
          {/* Creator Badge */}
          <div className="mb-4 p-3 rounded-lg bg-gradient-to-r from-blue-500/10 to-purple-500/10 border border-white/5">
            <div className="flex items-center gap-2">
              <span className="text-lg">🏴‍☠️</span>
              <div>
                <div className="text-[10px] text-zinc-500 uppercase tracking-wider">Creado por</div>
                <div className="text-xs font-bold text-gradient">CARBI DESIGNS</div>
              </div>
            </div>
            <div className="text-[10px] text-zinc-500 mt-1 tracking-wider">BLACK FLAG MISSION</div>
          </div>
          
          <div className="flex items-center gap-3 mb-4">
            <div className="w-10 h-10 rounded-full bg-zinc-800 flex items-center justify-center">
              {user?.picture ? (
                <img src={user.picture} alt="" className="w-10 h-10 rounded-full" />
              ) : (
                <User className="w-5 h-5 text-zinc-400" />
              )}
            </div>
            <div className="flex-1 min-w-0">
              <div className="text-sm font-medium text-white truncate">{user?.name}</div>
              <div className="text-xs text-zinc-500 truncate">{user?.email}</div>
            </div>
          </div>
          <Button
            variant="ghost"
            onClick={handleLogout}
            className="w-full justify-start text-zinc-400 hover:text-white"
            data-testid="logout-btn"
          >
            <LogOut className="w-4 h-4 mr-2" />
            Cerrar sesión
          </Button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="ml-64 p-8" data-testid="dashboard-main">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-3xl font-bold text-white mb-1">Dashboard</h1>
            <p className="text-zinc-400">Gestiona tus proyectos de video</p>
          </div>
          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setViewMode('grid')}
              className={viewMode === 'grid' ? 'text-white' : 'text-zinc-500'}
              data-testid="view-grid-btn"
            >
              <LayoutGrid className="w-5 h-5" />
            </Button>
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setViewMode('list')}
              className={viewMode === 'list' ? 'text-white' : 'text-zinc-500'}
              data-testid="view-list-btn"
            >
              <List className="w-5 h-5" />
            </Button>
          </div>
        </div>

        {/* Projects Grid */}
        {loading ? (
          <div className="flex items-center justify-center py-20">
            <Loader2 className="w-8 h-8 text-blue-500 animate-spin" />
          </div>
        ) : projects.length === 0 ? (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="text-center py-20"
          >
            <div className="w-20 h-20 rounded-2xl bg-zinc-900 flex items-center justify-center mx-auto mb-6">
              <Video className="w-10 h-10 text-zinc-600" />
            </div>
            <h2 className="text-xl font-semibold text-white mb-2">No hay proyectos</h2>
            <p className="text-zinc-400 mb-6">Crea tu primer video con IA</p>
            <Button
              onClick={() => navigate('/create')}
              className="btn-primary"
              data-testid="empty-state-create-btn"
            >
              <Plus className="w-5 h-5 mr-2" />
              Crear Video
            </Button>
          </motion.div>
        ) : (
          <div className={viewMode === 'grid' 
            ? 'grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6' 
            : 'space-y-4'
          }>
            {projects.map((project, index) => (
              <motion.div
                key={project.project_id}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: index * 0.05 }}
                className="card-dark cursor-pointer group"
                onClick={() => navigate(`/project/${project.project_id}`)}
                data-testid={`project-card-${project.project_id}`}
              >
                {/* Thumbnail */}
                <div className="relative aspect-video rounded-lg bg-zinc-800 mb-4 overflow-hidden">
                  {project.video_url ? (
                    <video 
                      src={`${process.env.REACT_APP_BACKEND_URL}${project.video_url}`}
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <div className="w-full h-full flex items-center justify-center">
                      <Video className="w-12 h-12 text-zinc-700" />
                    </div>
                  )}
                  
                  {/* Copyright Badge */}
                  <div className="absolute top-2 right-2">
                    <span className="copyright-badge">
                      <Shield className="w-3 h-3" />
                      Libre
                    </span>
                  </div>
                </div>

                {/* Info */}
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1 min-w-0">
                    <h3 className="text-lg font-semibold text-white truncate mb-1">
                      {project.title}
                    </h3>
                    <p className="text-sm text-zinc-400 truncate mb-2">
                      {project.prompt}
                    </p>
                    <div className="flex items-center gap-3">
                      {getStatusBadge(project.status)}
                      <span className="text-xs text-zinc-500">
                        <Clock className="w-3 h-3 inline mr-1" />
                        {new Date(project.created_at).toLocaleDateString()}
                      </span>
                    </div>
                  </div>
                  
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={(e) => {
                      e.stopPropagation();
                      handleDeleteProject(project.project_id);
                    }}
                    className="opacity-0 group-hover:opacity-100 transition-opacity text-zinc-400 hover:text-red-400"
                    data-testid={`delete-project-${project.project_id}`}
                  >
                    <Trash2 className="w-4 h-4" />
                  </Button>
                </div>
              </motion.div>
            ))}
          </div>
        )}
      </main>
    </div>
  );
};

export default Dashboard;
