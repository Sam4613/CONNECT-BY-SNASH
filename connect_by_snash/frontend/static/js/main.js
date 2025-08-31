/**
 * Connect by Snash - Main JavaScript Module
 * Core frontend functionality and application initialization
 */

// ===== GLOBAL CONFIGURATION =====

const SnashApp = {
  config: {
    apiBaseUrl: '/api/v1',
    wsUrl: window.location.protocol === 'https:' ? 'wss://' : 'ws://' + window.location.host + '/ws',
    version: '1.0.0',
    debug: false,
    theme: localStorage.getItem('snash-theme') || 'auto',
    language: localStorage.getItem('snash-language') || 'en'
  },
  
  state: {
    user: null,
    notifications: [],
    connections: new Map(),
    activeWorkflow: null,
    isOnline: navigator.onLine
  },
  
  modules: {},
  
  // Event system
  events: new EventTarget()
};

// ===== UTILITY FUNCTIONS =====

const Utils = {
  /**
   * Debounce function execution
   */
  debounce(func, wait, immediate = false) {
    let timeout;
    return function executedFunction(...args) {
      const later = () => {
        timeout = null;
        if (!immediate) func(...args);
      };
      const callNow = immediate && !timeout;
      clearTimeout(timeout);
      timeout = setTimeout(later, wait);
      if (callNow) func(...args);
    };
  },
  
  /**
   * Throttle function execution
   */
  throttle(func, limit) {
    let inThrottle;
    return function(...args) {
      if (!inThrottle) {
        func.apply(this, args);
        inThrottle = true;
        setTimeout(() => inThrottle = false, limit);
      }
    };
  },
  
  /**
   * Generate unique ID
   */
  generateId(prefix = 'snash') {
    return `${prefix}-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
  },
  
  /**
   * Format date/time
   */
  formatDateTime(date, options = {}) {
    const defaults = {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    };
    return new Intl.DateTimeFormat('en-US', { ...defaults, ...options }).format(new Date(date));
  },
  
  /**
   * Format file size
   */
  formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  },
  
  /**
   * Sanitize HTML content
   */
  sanitizeHtml(str) {
    const temp = document.createElement('div');
    temp.textContent = str;
    return temp.innerHTML;
  },
  
  /**
   * Copy text to clipboard
   */
  async copyToClipboard(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (err) {
      // Fallback for older browsers
      const textArea = document.createElement('textarea');
      textArea.value = text;
      document.body.appendChild(textArea);
      textArea.select();
      const success = document.execCommand('copy');
      document.body.removeChild(textArea);
      return success;
    }
  },
  
  /**
   * Download file from blob
   */
  downloadBlob(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  },
  
  /**
   * Validate email format
   */
  isValidEmail(email) {
    const re = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return re.test(email);
  },
  
  /**
   * Get nested object property safely
   */
  get(obj, path, defaultValue = null) {
    const keys = path.split('.');
    let result = obj;
    for (const key of keys) {
      if (result == null || typeof result !== 'object') {
        return defaultValue;
      }
      result = result[key];
    }
    return result !== undefined ? result : defaultValue;
  }
};

// ===== API CLIENT =====

class ApiClient {
  constructor(baseUrl) {
    this.baseUrl = baseUrl;
    this.defaultHeaders = {
      'Content-Type': 'application/json'
    };
  }
  
  setAuthToken(token) {
    if (token) {
      this.defaultHeaders['Authorization'] = `Bearer ${token}`;
    } else {
      delete this.defaultHeaders['Authorization'];
    }
  }
  
  async request(endpoint, options = {}) {
    const url = `${this.baseUrl}${endpoint}`;
    const config = {
      headers: { ...this.defaultHeaders, ...options.headers },
      ...options
    };
    
    try {
      const response = await fetch(url, config);
      
      if (!response.ok) {
        const error = await response.json().catch(() => ({ message: 'Network error' }));
        throw new Error(error.message || `HTTP ${response.status}`);
      }
      
      const contentType = response.headers.get('content-type');
      if (contentType && contentType.includes('application/json')) {
        return await response.json();
      }
      
      return response;
    } catch (error) {
      console.error('API Request failed:', error);
      throw error;
    }
  }
  
  async get(endpoint, params = {}) {
    const url = new URL(`${this.baseUrl}${endpoint}`);
    Object.keys(params).forEach(key => {
      if (params[key] !== null && params[key] !== undefined) {
        url.searchParams.append(key, params[key]);
      }
    });
    
    return this.request(url.pathname + url.search);
  }
  
  async post(endpoint, data = {}) {
    return this.request(endpoint, {
      method: 'POST',
      body: JSON.stringify(data)
    });
  }
  
  async put(endpoint, data = {}) {
    return this.request(endpoint, {
      method: 'PUT',
      body: JSON.stringify(data)
    });
  }
  
  async patch(endpoint, data = {}) {
    return this.request(endpoint, {
      method: 'PATCH',
      body: JSON.stringify(data)
    });
  }
  
  async delete(endpoint) {
    return this.request(endpoint, {
      method: 'DELETE'
    });
  }
  
  async upload(endpoint, formData) {
    const headers = { ...this.defaultHeaders };
    delete headers['Content-Type']; // Let browser set multipart boundary
    
    return this.request(endpoint, {
      method: 'POST',
      headers,
      body: formData
    });
  }
}

// ===== WEBSOCKET MANAGER =====

class WebSocketManager {
  constructor(url, options = {}) {
    this.url = url;
    this.options = {
      reconnectInterval: 5000,
      maxReconnectAttempts: 10,
      heartbeatInterval: 30000,
      ...options
    };
    this.ws = null;
    this.reconnectAttempts = 0;
    this.isConnecting = false;
    this.messageQueue = [];
    this.eventHandlers = new Map();
    this.heartbeatTimer = null;
    this.lastPong = Date.now();
    
    this.connect();
  }
  
  connect() {
    if (this.isConnecting || (this.ws && this.ws.readyState === WebSocket.CONNECTING)) {
      return;
    }
    
    this.isConnecting = true;
    
    try {
      this.ws = new WebSocket(this.url);
      
      this.ws.onopen = (event) => {
        console.log('WebSocket connected');
        this.isConnecting = false;
        this.reconnectAttempts = 0;
        this.startHeartbeat();
        
        // Send queued messages
        while (this.messageQueue.length > 0) {
          const message = this.messageQueue.shift();
          this.ws.send(JSON.stringify(message));
        }
        
        this.emit('connected', event);
      };
      
      this.ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.type === 'pong') {
            this.lastPong = Date.now();
            return;
          }
          this.handleMessage(data);
        } catch (error) {
          console.error('Failed to parse WebSocket message:', error);
        }
      };
      
      this.ws.onclose = (event) => {
        console.log('WebSocket disconnected:', event.code, event.reason);
        this.isConnecting = false;
        this.stopHeartbeat();
        this.emit('disconnected', event);
        
        if (!event.wasClean && this.reconnectAttempts < this.options.maxReconnectAttempts) {
          this.scheduleReconnect();
        }
      };
      
      this.ws.onerror = (error) => {
        console.error('WebSocket error:', error);
        this.isConnecting = false;
        this.emit('error', error);
      };
      
    } catch (error) {
      console.error('Failed to create WebSocket connection:', error);
      this.isConnecting = false;
      this.scheduleReconnect();
    }
  }
  
  startHeartbeat() {
    this.heartbeatTimer = setInterval(() => {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) {
        this.send({ type: 'ping', timestamp: Date.now() });
        
        // Check if we received a pong recently
        if (Date.now() - this.lastPong > this.options.heartbeatInterval * 2) {
          console.warn('WebSocket heartbeat timeout, reconnecting...');
          this.ws.close();
        }
      }
    }, this.options.heartbeatInterval);
  }
  
  stopHeartbeat() {
    if (this.heartbeatTimer) {
      clearInterval(this.heartbeatTimer);
      this.heartbeatTimer = null;
    }
  }
  
  scheduleReconnect() {
    if (this.reconnectAttempts >= this.options.maxReconnectAttempts) {
      console.error('Max reconnection attempts reached');
      this.emit('maxReconnectAttemptsReached');
      return;
    }
    
    this.reconnectAttempts++;
    console.log(`Scheduling reconnection attempt ${this.reconnectAttempts}/${this.options.maxReconnectAttempts}`);
    
    setTimeout(() => {
      this.connect();
    }, this.options.reconnectInterval * Math.pow(1.5, this.reconnectAttempts - 1)); // Exponential backoff
  }
  
  send(message) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(message));
    } else {
      // Queue message for when connection is restored
      this.messageQueue.push(message);
    }
  }
  
  handleMessage(data) {
    const { type, payload } = data;
    
    switch (type) {
      case 'workflow_status':
        this.emit('workflowStatus', payload);
        break;
      case 'node_execution':
        this.emit('nodeExecution', payload);
        break;
      case 'agent_response':
        this.emit('agentResponse', payload);
        break;
      case 'system_notification':
        this.emit('systemNotification', payload);
        break;
      case 'user_notification':
        this.emit('userNotification', payload);
        break;
      case 'error':
        this.emit('error', payload);
        break;
      default:
        this.emit('message', data);
    }
  }
  
  on(event, handler) {
    if (!this.eventHandlers.has(event)) {
      this.eventHandlers.set(event, []);
    }
    this.eventHandlers.get(event).push(handler);
  }
  
  off(event, handler) {
    if (this.eventHandlers.has(event)) {
      const handlers = this.eventHandlers.get(event);
      const index = handlers.indexOf(handler);
      if (index > -1) {
        handlers.splice(index, 1);
      }
    }
  }
  
  emit(event, data) {
    if (this.eventHandlers.has(event)) {
      this.eventHandlers.get(event).forEach(handler => {
        try {
          handler(data);
        } catch (error) {
          console.error(`Error in event handler for ${event}:`, error);
        }
      });
    }
  }
  
  disconnect() {
    this.stopHeartbeat();
    if (this.ws) {
      this.ws.close(1000, 'Client disconnect');
      this.ws = null;
    }
  }
  
  getConnectionState() {
    if (!this.ws) return 'disconnected';
    
    switch (this.ws.readyState) {
      case WebSocket.CONNECTING: return 'connecting';
      case WebSocket.OPEN: return 'connected';
      case WebSocket.CLOSING: return 'closing';
      case WebSocket.CLOSED: return 'disconnected';
      default: return 'unknown';
    }
  }
}



// ===== NOTIFICATION SYSTEM =====
class NotificationManager {
    constructor() {
        this.container = this.createContainer();
    }
    
    createContainer() {
        let container = document.getElementById('toast-container');
        if (!container) {
            container = document.createElement('div');
            container.id = 'toast-container';
            container.className = 'position-fixed top-0 end-0 p-3';
            container.style.zIndex = '1070';
            document.body.appendChild(container);
        }
        return container;
    }
    
    show(message, type = 'info', duration = CONFIG.ui.toastDuration) {
        const toast = this.createToast(message, type);
        this.container.appendChild(toast);
        
        // Trigger animation
        setTimeout(() => {
            toast.classList.add('show');
        }, 10);
        
        // Auto-hide
        if (duration > 0) {
            setTimeout(() => {
                this.hide(toast);
            }, duration);
        }
        
        return toast;
    }
    
    createToast(message, type) {
        const toast = document.createElement('div');
        toast.className = `toast align-items-center text-white bg-${this.getBootstrapClass(type)} border-0`;
        toast.setAttribute('role', 'alert');
        toast.setAttribute('aria-live', 'assertive');
        toast.setAttribute('aria-atomic', 'true');
        
        toast.innerHTML = `
            <div class="d-flex">
                <div class="toast-body">
                    <i class="${this.getIcon(type)} me-2"></i>
                    ${message}
                </div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
            </div>
        `;
        
        // Add click handler for close button
        const closeBtn = toast.querySelector('.btn-close');
        closeBtn.addEventListener('click', () => this.hide(toast));
        
        return toast;
    }
    
    hide(toast) {
        toast.classList.remove('show');
        setTimeout(() => {
            if (toast.parentNode) {
                toast.parentNode.removeChild(toast);
            }
        }, 300);
    }
    
    getBootstrapClass(type) {
        const classes = {
            success: 'success',
            error: 'danger',
            warning: 'warning',
            info: 'info'
        };
        return classes[type] || 'info';
    }
    
    getIcon(type) {
        const icons = {
            success: 'fas fa-check-circle',
            error: 'fas fa-exclamation-circle',
            warning: 'fas fa-exclamation-triangle',
            info: 'fas fa-info-circle'
        };
        return icons[type] || 'fas fa-info-circle';
    }
}

// ===== THEME MANAGER =====
class ThemeManager {
    constructor() {
        this.currentTheme = this.getStoredTheme() || this.getPreferredTheme();
        this.applyTheme(this.currentTheme);
        this.setupEventListeners();
    }
    
    getStoredTheme() {
        return localStorage.getItem('theme');
    }
    
    setStoredTheme(theme) {
        localStorage.setItem('theme', theme);
    }
    
    getPreferredTheme() {
        if (window.matchMedia('(prefers-color-scheme: dark)').matches) {
            return 'dark';
        }
        return 'light';
    }
    
    applyTheme(theme) {
        document.documentElement.setAttribute('data-bs-theme', theme);
        this.currentTheme = theme;
        this.setStoredTheme(theme);
        this.updateThemeToggle();
    }
    
    toggleTheme() {
        const newTheme = this.currentTheme === 'dark' ? 'light' : 'dark';
        this.applyTheme(newTheme);
    }
    
    updateThemeToggle() {
        const toggles = document.querySelectorAll('[data-bs-theme-toggle]');
        toggles.forEach(toggle => {
            const icon = toggle.querySelector('i');
            if (icon) {
                icon.className = this.currentTheme === 'dark' ? 'fas fa-sun' : 'fas fa-moon';
            }
        });
    }
    
    setupEventListeners() {
        // Theme toggle buttons
        document.addEventListener('click', (e) => {
            if (e.target.closest('[data-bs-theme-toggle]')) {
                e.preventDefault();
                this.toggleTheme();
            }
        });
        
        // System theme change detection
        window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
            if (!this.getStoredTheme()) {
                this.applyTheme(this.getPreferredTheme());
            }
        });
    }
}

// ===== UTILITY FUNCTIONS =====

// Debounce function
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// Throttle function
function throttle(func, limit) {
    let inThrottle;
    return function() {
        const args = arguments;
        const context = this;
        if (!inThrottle) {
            func.apply(context, args);
            inThrottle = true;
            setTimeout(() => inThrottle = false, limit);
        }
    };
}

// Format file size
function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

// Format duration
function formatDuration(seconds) {
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const secs = Math.floor(seconds % 60);
    
    if (hours > 0) {
        return `${hours}h ${minutes}m ${secs}s`;
    } else if (minutes > 0) {
        return `${minutes}m ${secs}s`;
    } else {
        return `${secs}s`;
    }
}

// Format relative time
function formatRelativeTime(date) {
    const now = new Date();
    const diff = now - new Date(date);
    const seconds = Math.floor(diff / 1000);
    const minutes = Math.floor(seconds / 60);
    const hours = Math.floor(minutes / 60);
    const days = Math.floor(hours / 24);
    
    if (days > 0) {
        return `${days} day${days > 1 ? 's' : ''} ago`;
    } else if (hours > 0) {
        return `${hours} hour${hours > 1 ? 's' : ''} ago`;
    } else if (minutes > 0) {
        return `${minutes} minute${minutes > 1 ? 's' : ''} ago`;
    } else {
        return 'Just now';
    }
}

// Copy to clipboard
async function copyToClipboard(text) {
    try {
        await navigator.clipboard.writeText(text);
        showToast('Copied to clipboard', 'success');
    } catch (error) {
        console.error('Failed to copy to clipboard:', error);
        showToast('Failed to copy to clipboard', 'error');
    }
}

// Download file
function downloadFile(data, filename, type = 'application/json') {
    const blob = new Blob([data], { type });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.URL.revokeObjectURL(url);
}

// Validate email
function isValidEmail(email) {
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return emailRegex.test(email);
}

// Generate UUID
function generateUUID() {
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
        const r = Math.random() * 16 | 0;
        const v = c == 'x' ? r : (r & 0x3 | 0x8);
        return v.toString(16);
    });
}

// ===== FORM UTILITIES =====

// Auto-save form data
function setupAutoSave(formSelector, key, interval = 30000) {
    const form = document.querySelector(formSelector);
    if (!form) return;
    
    // Load saved data
    const savedData = localStorage.getItem(key);
    if (savedData) {
        try {
            const data = JSON.parse(savedData);
            Object.keys(data).forEach(name => {
                const field = form.querySelector(`[name="${name}"]`);
                if (field) {
                    if (field.type === 'checkbox' || field.type === 'radio') {
                        field.checked = data[name];
                    } else {
                        field.value = data[name];
                    }
                }
            });
        } catch (error) {
            console.error('Error loading saved form data:', error);
        }
    }
    
    // Auto-save on change
    const saveData = debounce(() => {
        const formData = new FormData(form);
        const data = {};
        for (const [name, value] of formData.entries()) {
            data[name] = value;
        }
        localStorage.setItem(key, JSON.stringify(data));
    }, 1000);
    
    form.addEventListener('input', saveData);
    form.addEventListener('change', saveData);
    
    // Periodic save
    setInterval(saveData, interval);
    
    // Clear on submit
    form.addEventListener('submit', () => {
        localStorage.removeItem(key);
    });
}

// Form validation
function validateForm(form) {
    const errors = [];
    const requiredFields = form.querySelectorAll('[required]');
    
    requiredFields.forEach(field => {
        if (!field.value.trim()) {
            errors.push(`${field.name || field.id} is required`);
            field.classList.add('is-invalid');
        } else {
            field.classList.remove('is-invalid');
        }
    });
    
    // Email validation
    const emailFields = form.querySelectorAll('input[type="email"]');
    emailFields.forEach(field => {
        if (field.value && !isValidEmail(field.value)) {
            errors.push(`${field.name || field.id} must be a valid email`);
            field.classList.add('is-invalid');
        }
    });
    
    return errors;
}

// ===== NOTIFICATION MANAGER =====

class NotificationManager {
  constructor() {
    this.notifications = [];
    this.container = null;
    this.init();
  }
  
  init() {
    // Create toast container if it doesn't exist
    this.container = document.getElementById('toast-container');
    if (!this.container) {
      this.container = document.createElement('div');
      this.container.id = 'toast-container';
      this.container.className = 'toast-container position-fixed top-0 end-0 p-3';
      this.container.style.zIndex = '9999';
      document.body.appendChild(this.container);
    }
  }
  
  show(message, type = 'info', options = {}) {
    const config = {
      duration: 5000,
      closable: true,
      persistent: false,
      ...options
    };
    
    const id = Utils.generateId('toast');
    const toast = this.createToast(id, message, type, config);
    
    this.container.appendChild(toast);
    this.notifications.push({ id, element: toast, type, message, timestamp: Date.now() });
    
    // Trigger animation
    requestAnimationFrame(() => {
      toast.classList.add('show');
    });
    
    // Auto-remove if not persistent
    if (!config.persistent) {
      setTimeout(() => {
        this.remove(id);
      }, config.duration);
    }
    
    return id;
  }
  
  createToast(id, message, type, config) {
    const toast = document.createElement('div');
    toast.id = id;
    toast.className = `toast toast-${type}`;
    toast.setAttribute('role', 'alert');
    toast.setAttribute('aria-live', 'assertive');
    toast.setAttribute('aria-atomic', 'true');
    
    const iconMap = {
      success: 'fas fa-check-circle',
      error: 'fas fa-exclamation-circle',
      warning: 'fas fa-exclamation-triangle',
      info: 'fas fa-info-circle'
    };
    
    toast.innerHTML = `
      <div class="toast-header">
        <i class="${iconMap[type] || iconMap.info} me-2"></i>
        <strong class="me-auto">${this.getTypeTitle(type)}</strong>
        <small class="text-muted">now</small>
        ${config.closable ? '<button type="button" class="btn-close" data-bs-dismiss="toast"></button>' : ''}
      </div>
      <div class="toast-body">${message}</div>
    `;
    
    // Add close handler
    if (config.closable) {
      const closeBtn = toast.querySelector('.btn-close');
      closeBtn.addEventListener('click', () => this.remove(id));
    }
    
    return toast;
  }
  
  getTypeTitle(type) {
    const titles = {
      success: 'Success',
      error: 'Error',
      warning: 'Warning',
      info: 'Information'
    };
    return titles[type] || 'Notification';
  }
  
  remove(id) {
    const notification = this.notifications.find(n => n.id === id);
    if (notification) {
      notification.element.classList.remove('show');
      setTimeout(() => {
        if (notification.element.parentNode) {
          notification.element.remove();
        }
        this.notifications = this.notifications.filter(n => n.id !== id);
      }, 300);
    }
  }
  
  clear() {
    this.notifications.forEach(notification => {
      this.remove(notification.id);
    });
  }
  
  success(message, options) {
    return this.show(message, 'success', options);
  }
  
  error(message, options) {
    return this.show(message, 'error', options);
  }
  
  warning(message, options) {
    return this.show(message, 'warning', options);
  }
  
  info(message, options) {
    return this.show(message, 'info', options);
  }
}

// ===== LOADING MANAGER =====

class LoadingManager {
  constructor() {
    this.overlay = null;
    this.activeLoaders = new Set();
    this.init();
  }
  
  init() {
    // Create loading overlay if it doesn't exist
    this.overlay = document.getElementById('loading-overlay');
    if (!this.overlay) {
      this.overlay = document.createElement('div');
      this.overlay.id = 'loading-overlay';
      this.overlay.className = 'loading-overlay';
      this.overlay.innerHTML = `
        <div class="loading-content">
          <div class="loading-spinner"></div>
          <div class="loading-message">Loading...</div>
        </div>
      `;
      document.body.appendChild(this.overlay);
    }
  }
  
  show(message = 'Loading...', id = null) {
    const loaderId = id || Utils.generateId('loader');
    this.activeLoaders.add(loaderId);
    
    const messageElement = this.overlay.querySelector('.loading-message');
    if (messageElement) {
      messageElement.textContent = message;
    }
    
    this.overlay.style.display = 'flex';
    document.body.style.overflow = 'hidden';
    
    return loaderId;
  }
  
  hide(id = null) {
    if (id) {
      this.activeLoaders.delete(id);
    } else {
      this.activeLoaders.clear();
    }
    
    if (this.activeLoaders.size === 0) {
      this.overlay.style.display = 'none';
      document.body.style.overflow = '';
    }
  }
  
  isVisible() {
    return this.overlay.style.display === 'flex';
  }
}

// ===== FORM VALIDATOR =====

class FormValidator {
  constructor(form, rules = {}) {
    this.form = typeof form === 'string' ? document.querySelector(form) : form;
    this.rules = rules;
    this.errors = {};
    this.init();
  }
  
  init() {
    if (!this.form) return;
    
    this.form.addEventListener('submit', (e) => {
      if (!this.validate()) {
        e.preventDefault();
        e.stopPropagation();
      }
    });
    
    // Real-time validation
    this.form.addEventListener('input', Utils.debounce((e) => {
      if (this.rules[e.target.name]) {
        this.validateField(e.target.name, e.target.value);
      }
    }, 300));
  }
  
  validate() {
    this.errors = {};
    let isValid = true;
    
    Object.keys(this.rules).forEach(fieldName => {
      const field = this.form.querySelector(`[name="${fieldName}"]`);
      if (field) {
        const fieldValid = this.validateField(fieldName, field.value);
        if (!fieldValid) isValid = false;
      }
    });
    
    return isValid;
  }
  
  validateField(fieldName, value) {
    const rules = this.rules[fieldName];
    if (!rules) return true;
    
    let isValid = true;
    const errors = [];
    
    // Required validation
    if (rules.required && (!value || value.trim() === '')) {
      errors.push(rules.messages?.required || `${fieldName} is required`);
      isValid = false;
    }
    
    // Skip other validations if field is empty and not required
    if (!value && !rules.required) {
      this.clearFieldError(fieldName);
      return true;
    }
    
    // Min length validation
    if (rules.minLength && value.length < rules.minLength) {
      errors.push(rules.messages?.minLength || `${fieldName} must be at least ${rules.minLength} characters`);
      isValid = false;
    }
    
    // Max length validation
    if (rules.maxLength && value.length > rules.maxLength) {
      errors.push(rules.messages?.maxLength || `${fieldName} must be no more than ${rules.maxLength} characters`);
      isValid = false;
    }
    
    // Email validation
    if (rules.email && !Utils.isValidEmail(value)) {
      errors.push(rules.messages?.email || 'Please enter a valid email address');
      isValid = false;
    }
    
    // Pattern validation
    if (rules.pattern && !rules.pattern.test(value)) {
      errors.push(rules.messages?.pattern || `${fieldName} format is invalid`);
      isValid = false;
    }
    
    // Custom validation
    if (rules.custom && typeof rules.custom === 'function') {
      const customResult = rules.custom(value);
      if (customResult !== true) {
        errors.push(customResult || `${fieldName} is invalid`);
        isValid = false;
      }
    }
    
    if (isValid) {
      this.clearFieldError(fieldName);
    } else {
      this.showFieldError(fieldName, errors[0]);
    }
    
    return isValid;
  }
  
  showFieldError(fieldName, message) {
    const field = this.form.querySelector(`[name="${fieldName}"]`);
    if (!field) return;
    
    field.classList.add('is-invalid');
    
    let errorElement = field.parentNode.querySelector('.invalid-feedback');
    if (!errorElement) {
      errorElement = document.createElement('div');
      errorElement.className = 'invalid-feedback';
      field.parentNode.appendChild(errorElement);
    }
    
    errorElement.textContent = message;
    this.errors[fieldName] = message;
  }
  
  clearFieldError(fieldName) {
    const field = this.form.querySelector(`[name="${fieldName}"]`);
    if (!field) return;
    
    field.classList.remove('is-invalid');
    
    const errorElement = field.parentNode.querySelector('.invalid-feedback');
    if (errorElement) {
      errorElement.remove();
    }
    
    delete this.errors[fieldName];
  }
  
  getErrors() {
    return { ...this.errors };
  }
  
  hasErrors() {
    return Object.keys(this.errors).length > 0;
  }
}

// ===== MAIN APPLICATION CLASS =====

class SnashApplication {
  constructor() {
    this.api = null;
    this.ws = null;
    this.notifications = null;
    this.loading = null;
    this.modules = new Map();
    this.initialized = false;
  }
  
  async init() {
    if (this.initialized) return;
    
    try {
      console.log('Initializing Connect by Snash Application...');
      
      // Initialize core components
      this.api = new ApiClient(SnashApp.config.apiBaseUrl);
      this.ws = new WebSocketManager(SnashApp.config.wsUrl);
      this.notifications = new NotificationManager();
      this.loading = new LoadingManager();
      
      // Set up authentication
      const token = localStorage.getItem('snash-auth-token');
      if (token) {
        this.api.setAuthToken(token);
        SnashApp.state.user = await this.loadUserProfile();
      }
      
      // Set up WebSocket event handlers
      this.setupWebSocketHandlers();
      
      // Set up global event handlers
      this.setupGlobalEventHandlers();
      
      // Initialize theme
      this.initializeTheme();
      
      // Load initial data
      await this.loadInitialData();
      
      // Load page-specific modules
      await this.loadPageModules();
      
      this.initialized = true;
      console.log('Application initialized successfully');
      
      // Emit initialization complete event
      SnashApp.events.dispatchEvent(new CustomEvent('app:initialized'));
      
    } catch (error) {
      console.error('Failed to initialize application:', error);
      this.notifications.error('Failed to initialize application. Please refresh the page.');
    }
  }
  
  setupWebSocketHandlers() {
    this.ws.on('connected', () => {
      console.log('WebSocket connected');
      SnashApp.state.isOnline = true;
      this.updateConnectionStatus(true);
    });
    
    this.ws.on('disconnected', () => {
      console.log('WebSocket disconnected');
      SnashApp.state.isOnline = false;
      this.updateConnectionStatus(false);
    });
    
    this.ws.on('workflowStatus', (data) => {
      SnashApp.events.dispatchEvent(new CustomEvent('workflow:status', { detail: data }));
    });
    
    this.ws.on('nodeExecution', (data) => {
      SnashApp.events.dispatchEvent(new CustomEvent('node:execution', { detail: data }));
    });
    
    this.ws.on('agentResponse', (data) => {
      SnashApp.events.dispatchEvent(new CustomEvent('agent:response', { detail: data }));
    });
    
    this.ws.on('systemNotification', (data) => {
      this.notifications.info(data.message, { duration: data.duration || 5000 });
    });
    
    this.ws.on('userNotification', (data) => {
      this.notifications.show(data.message, data.type || 'info', {
        duration: data.duration || 5000,
        persistent: data.persistent || false
      });
      this.addNotificationToDropdown(data);
    });
    
    this.ws.on('error', (error) => {
      console.error('WebSocket error:', error);
      this.notifications.error('Connection error occurred');
    });
  }
  
  setupGlobalEventHandlers() {
    // Online/offline detection
    window.addEventListener('online', () => {
      SnashApp.state.isOnline = true;
      this.notifications.success('Connection restored');
    });
    
    window.addEventListener('offline', () => {
      SnashApp.state.isOnline = false;
      this.notifications.warning('Connection lost. Working offline.');
    });
    
    // Keyboard shortcuts
    document.addEventListener('keydown', (e) => {
      // Ctrl/Cmd + K for search
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault();
        this.openGlobalSearch();
      }
      
      // Ctrl/Cmd + S for save (if in workflow builder)
      if ((e.ctrlKey || e.metaKey) && e.key === 's') {
        if (window.location.pathname.includes('workflow-builder')) {
          e.preventDefault();
          SnashApp.events.dispatchEvent(new CustomEvent('workflow:save'));
        }
      }
    });
    
    // Page visibility changes
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) {
        SnashApp.events.dispatchEvent(new CustomEvent('app:hidden'));
      } else {
        SnashApp.events.dispatchEvent(new CustomEvent('app:visible'));
      }
    });
  }
  
  async loadUserProfile() {
    try {
      const userData = await this.api.get('/auth/profile');
      this.updateUserUI(userData);
      return userData;
    } catch (error) {
      console.error('Failed to load user profile:', error);
      return null;
    }
  }
  
  async loadInitialData() {
    const loaderId = this.loading.show('Loading application data...');
    
    try {
      // Load notifications
      const notifications = await this.api.get('/notifications');
      this.updateNotificationBadge(notifications.unread_count || 0);
      
      // Load user preferences
      if (SnashApp.state.user) {
        const preferences = await this.api.get('/user/preferences');
        this.applyUserPreferences(preferences);
      }
      
    } catch (error) {
      console.error('Error loading initial data:', error);
      this.notifications.error('Failed to load some application data');
    } finally {
      this.loading.hide(loaderId);
    }
  }
  
  async loadPageModules() {
    const path = window.location.pathname;
    
    // Load workflow builder module
    if (path.includes('workflow-builder')) {
      await this.loadModule('workflow-builder');
    }
    
    // Load dashboard module
    if (path === '/' || path.includes('dashboard')) {
      await this.loadModule('dashboard');
    }
  }
  
  async loadModule(moduleName) {
    if (this.modules.has(moduleName)) {
      return this.modules.get(moduleName);
    }
    
    try {
      const moduleScript = document.createElement('script');
      moduleScript.src = `/static/js/modules/${moduleName}.js`;
      moduleScript.async = true;
      
      return new Promise((resolve, reject) => {
        moduleScript.onload = () => {
          console.log(`Module ${moduleName} loaded successfully`);
          this.modules.set(moduleName, true);
          resolve(true);
        };
        
        moduleScript.onerror = () => {
          console.warn(`Failed to load module: ${moduleName}`);
          reject(new Error(`Module ${moduleName} failed to load`));
        };
        
        document.head.appendChild(moduleScript);
      });
    } catch (error) {
      console.error(`Error loading module ${moduleName}:`, error);
      return false;
    }
  }
  
  initializeTheme() {
    const savedTheme = SnashApp.config.theme;
    this.applyTheme(savedTheme);
    
    // Theme toggle button
    const themeToggle = document.getElementById('theme-toggle');
    if (themeToggle) {
      themeToggle.addEventListener('click', () => {
        const currentTheme = document.documentElement.getAttribute('data-theme');
        const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
        this.applyTheme(newTheme);
        localStorage.setItem('snash-theme', newTheme);
        SnashApp.config.theme = newTheme;
      });
    }
    
    // Listen for system theme changes
    if (window.matchMedia) {
      window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (e) => {
        if (SnashApp.config.theme === 'auto') {
          this.applyTheme('auto');
        }
      });
    }
  }
  
  applyTheme(theme) {
    let actualTheme = theme;
    
    if (theme === 'auto') {
      const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
      actualTheme = prefersDark ? 'dark' : 'light';
    }
    
    document.documentElement.setAttribute('data-theme', actualTheme);
    
    // Update theme toggle icon
    const themeToggle = document.getElementById('theme-toggle');
    if (themeToggle) {
      const icon = themeToggle.querySelector('i');
      if (icon) {
        icon.className = actualTheme === 'dark' ? 'fas fa-sun' : 'fas fa-moon';
      }
    }
  }
  
  updateUserUI(userData) {
    const userNameElement = document.getElementById('user-name');
    const userAvatarElement = document.getElementById('user-avatar');
    const userEmailElement = document.getElementById('user-email');
    
    if (userNameElement) {
      userNameElement.textContent = userData.name || 'User';
    }
    
    if (userEmailElement) {
      userEmailElement.textContent = userData.email || '';
    }
    
    if (userAvatarElement && userData.avatar) {
      userAvatarElement.src = userData.avatar;
    }
  }
  
  updateConnectionStatus(connected) {
    const statusElement = document.getElementById('connection-status');
    if (statusElement) {
      statusElement.className = connected ? 'status-dot online' : 'status-dot offline';
      statusElement.title = connected ? 'Connected' : 'Disconnected';
    }
  }
  
  updateNotificationBadge(count) {
    const badge = document.querySelector('.notification-badge');
    if (badge) {
      if (count > 0) {
        badge.textContent = count > 99 ? '99+' : count;
        badge.style.display = 'inline-block';
      } else {
        badge.style.display = 'none';
      }
    }
  }
  
  addNotificationToDropdown(notification) {
    const dropdown = document.getElementById('notification-dropdown');
    if (!dropdown) return;
    
    const item = document.createElement('div');
    item.className = 'notification-item';
    item.innerHTML = `
      <div class="notification-content">
        <div class="notification-title">${notification.title || 'Notification'}</div>
        <div class="notification-message">${notification.message}</div>
        <div class="notification-time">${Utils.formatDateTime(notification.timestamp || Date.now())}</div>
      </div>
      <button class="btn btn-sm btn-outline-secondary mark-read" data-id="${notification.id}">
        <i class="fas fa-check"></i>
      </button>
    `;
    
    dropdown.insertBefore(item, dropdown.firstChild);
    
    // Add click handler for mark as read
    const markReadBtn = item.querySelector('.mark-read');
    markReadBtn.addEventListener('click', () => {
      this.markNotificationAsRead(notification.id);
      item.remove();
    });
  }
  
  async markNotificationAsRead(notificationId) {
    try {
      await this.api.post(`/notifications/${notificationId}/read`);
    } catch (error) {
      console.error('Error marking notification as read:', error);
    }
  }
  
  openGlobalSearch() {
    // Implementation for global search modal
    console.log('Opening global search...');
  }
  
  applyUserPreferences(preferences) {
    if (preferences.theme && preferences.theme !== SnashApp.config.theme) {
      this.applyTheme(preferences.theme);
      SnashApp.config.theme = preferences.theme;
    }
    
    if (preferences.language && preferences.language !== SnashApp.config.language) {
      SnashApp.config.language = preferences.language;
      // Apply language changes if needed
    }
  }
}

// ===== GLOBAL INITIALIZATION =====

// Create global application instance
const app = new SnashApplication();

// Initialize when DOM is ready
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => app.init());
} else {
  app.init();
}

// Make app and utilities globally available
window.SnashApp = SnashApp;
window.app = app;
window.Utils = Utils;

// Convenience functions
window.showToast = (message, type = 'info', options = {}) => {
  if (app.notifications) {
    return app.notifications.show(message, type, options);
  }
};

window.showLoading = (message = 'Loading...') => {
  if (app.loading) {
    return app.loading.show(message);
  }
};

window.hideLoading = (id = null) => {
  if (app.loading) {
    app.loading.hide(id);
  }
};

console.log('Connect by Snash - Main JavaScript Module Loaded');

// ===== ADDITIONAL GLOBAL EVENT HANDLERS =====

// Set up additional global event handlers after app initialization
SnashApp.events.addEventListener('app:initialized', () => {
  setupAdditionalEventHandlers();
  initializePageFeatures();
});

function setupAdditionalEventHandlers() {
  // Sidebar toggle
  document.addEventListener('click', (e) => {
    if (e.target.closest('[data-sidebar-toggle]')) {
      e.preventDefault();
      const sidebar = document.querySelector('.sidebar');
      if (sidebar) {
        sidebar.classList.toggle('collapsed');
      }
    }
  });
  
  // Mobile sidebar overlay
  document.addEventListener('click', (e) => {
    if (e.target.classList.contains('sidebar-overlay')) {
      const sidebar = document.querySelector('.sidebar');
      if (sidebar) {
        sidebar.classList.remove('show');
      }
    }
  });
  
  // Copy buttons
  document.addEventListener('click', (e) => {
    if (e.target.closest('[data-copy]')) {
      e.preventDefault();
      const text = e.target.closest('[data-copy]').getAttribute('data-copy');
      Utils.copyToClipboard(text);
    }
  });
  
  // Confirm dialogs
  document.addEventListener('click', (e) => {
    if (e.target.closest('[data-confirm]')) {
      const message = e.target.closest('[data-confirm]').getAttribute('data-confirm');
      if (!confirm(message)) {
        e.preventDefault();
        e.stopPropagation();
      }
    }
  });
  
  // Auto-resize textareas
  document.addEventListener('input', (e) => {
    if (e.target.tagName === 'TEXTAREA' && e.target.hasAttribute('data-auto-resize')) {
      e.target.style.height = 'auto';
      e.target.style.height = e.target.scrollHeight + 'px';
    }
  });
  
  // Form auto-save
  const autoSaveForms = document.querySelectorAll('[data-auto-save]');
  autoSaveForms.forEach(form => {
    const key = form.getAttribute('data-auto-save');
    setupAutoSave(`#${form.id}`, key);
  });
}

function initializePageFeatures() {
  // Initialize Bootstrap components if available
  if (typeof bootstrap !== 'undefined') {
    // Initialize tooltips
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
      return new bootstrap.Tooltip(tooltipTriggerEl);
    });
    
    // Initialize popovers
    const popoverTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'));
    popoverTriggerList.map(function (popoverTriggerEl) {
      return new bootstrap.Popover(popoverTriggerEl);
    });
    
    // Initialize dropdowns
    const dropdownElementList = [].slice.call(document.querySelectorAll('.dropdown-toggle'));
    dropdownElementList.map(function (dropdownToggleEl) {
      return new bootstrap.Dropdown(dropdownToggleEl);
    });
  }
  
  // Setup search functionality
  const searchInputs = document.querySelectorAll('[data-search]');
  searchInputs.forEach(input => {
    const target = input.getAttribute('data-search');
    const searchHandler = Utils.debounce((query) => {
      filterElements(target, query);
    }, 300);
    
    input.addEventListener('input', (e) => {
      searchHandler(e.target.value);
    });
  });
}

function filterElements(selector, query) {
  const elements = document.querySelectorAll(selector);
  const searchTerm = query.toLowerCase();
  
  elements.forEach(element => {
    const text = element.textContent.toLowerCase();
    const matches = text.includes(searchTerm);
    element.style.display = matches ? '' : 'none';
  });
}

// Auto-save form data
function setupAutoSave(formSelector, key, interval = 30000) {
  const form = document.querySelector(formSelector);
  if (!form) return;
  
  // Load saved data
  const savedData = localStorage.getItem(key);
  if (savedData) {
    try {
      const data = JSON.parse(savedData);
      Object.keys(data).forEach(name => {
        const field = form.querySelector(`[name="${name}"]`);
        if (field) {
          if (field.type === 'checkbox' || field.type === 'radio') {
            field.checked = data[name];
          } else {
            field.value = data[name];
          }
        }
      });
    } catch (error) {
      console.error('Error loading saved form data:', error);
    }
  }
  
  // Auto-save on change
  const saveData = Utils.debounce(() => {
    const formData = new FormData(form);
    const data = {};
    for (const [name, value] of formData.entries()) {
      data[name] = value;
    }
    localStorage.setItem(key, JSON.stringify(data));
  }, 1000);
  
  form.addEventListener('input', saveData);
  form.addEventListener('change', saveData);
  
  // Periodic save
  setInterval(saveData, interval);
  
  // Clear on submit
  form.addEventListener('submit', () => {
    localStorage.removeItem(key);
  });
}

// ===== EXPORT FOR GLOBAL ACCESS =====
window.ConnectBySnash = {
  app: () => app,
  SnashApp,
  Utils,
  ApiClient,
  WebSocketManager,
  NotificationManager,
  LoadingManager,
  FormValidator
};

// Legacy compatibility
window.api = () => app.api;
window.wsManager = () => app.ws;
window.notificationManager = () => app.notifications;