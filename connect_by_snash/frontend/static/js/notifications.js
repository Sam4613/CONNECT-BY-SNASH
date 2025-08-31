// ===== NOTIFICATION SYSTEM =====
// Connect by Snash - Advanced Notification Management
// Handles toast notifications, real-time updates, and notification center

class AdvancedNotificationManager {
  constructor(options = {}) {
    this.options = {
      container: options.container || 'notification-container',
      position: options.position || 'top-right',
      maxNotifications: options.maxNotifications || 5,
      defaultDuration: options.defaultDuration || 5000,
      enableSound: options.enableSound || false,
      enableVibration: options.enableVibration || false,
      persistentTypes: options.persistentTypes || ['error'],
      ...options
    };
    
    this.notifications = new Map();
    this.queue = [];
    this.container = null;
    this.soundEnabled = this.options.enableSound;
    this.vibrationEnabled = this.options.enableVibration;
    
    this.init();
  }
  
  init() {
    this.createContainer();
    this.setupEventListeners();
    this.loadSettings();
    
    console.log('Advanced Notification Manager initialized');
  }
  
  createContainer() {
    // Remove existing container
    const existing = document.getElementById(this.options.container);
    if (existing) {
      existing.remove();
    }
    
    // Create new container
    this.container = document.createElement('div');
    this.container.id = this.options.container;
    this.container.className = `notification-container position-${this.options.position}`;
    this.container.setAttribute('aria-live', 'polite');
    this.container.setAttribute('aria-atomic', 'false');
    
    document.body.appendChild(this.container);
  }
  
  setupEventListeners() {
    // Listen for notification settings changes
    document.addEventListener('notification:settings-changed', (e) => {
      this.updateSettings(e.detail);
    });
    
    // Listen for page visibility changes
    document.addEventListener('visibilitychange', () => {
      if (!document.hidden) {
        this.processQueue();
      }
    });
    
    // Listen for focus changes
    window.addEventListener('focus', () => {
      this.processQueue();
    });
  }
  
  loadSettings() {
    try {
      const settings = localStorage.getItem('snash-notification-settings');
      if (settings) {
        const parsed = JSON.parse(settings);
        this.soundEnabled = parsed.soundEnabled ?? this.soundEnabled;
        this.vibrationEnabled = parsed.vibrationEnabled ?? this.vibrationEnabled;
      }
    } catch (error) {
      console.warn('Could not load notification settings:', error);
    }
  }
  
  saveSettings() {
    try {
      const settings = {
        soundEnabled: this.soundEnabled,
        vibrationEnabled: this.vibrationEnabled
      };
      localStorage.setItem('snash-notification-settings', JSON.stringify(settings));
    } catch (error) {
      console.warn('Could not save notification settings:', error);
    }
  }
  
  show(message, type = 'info', options = {}) {
    const notification = this.createNotification(message, type, options);
    
    // Add to queue if page is hidden or too many notifications
    if (document.hidden || this.notifications.size >= this.options.maxNotifications) {
      this.queue.push(notification);
      return notification.id;
    }
    
    this.displayNotification(notification);
    return notification.id;
  }
  
  createNotification(message, type, options) {
    const id = this.generateId();
    const timestamp = Date.now();
    
    const notification = {
      id,
      message: this.sanitizeMessage(message),
      type: this.validateType(type),
      timestamp,
      duration: options.duration ?? this.getDurationForType(type),
      persistent: options.persistent ?? this.isPersistentType(type),
      title: options.title || null,
      icon: options.icon || this.getIconForType(type),
      actions: options.actions || [],
      data: options.data || {},
      priority: options.priority || 'normal',
      category: options.category || 'general',
      ...options
    };
    
    return notification;
  }
  
  displayNotification(notification) {
    const element = this.createNotificationElement(notification);
    
    // Add to container with animation
    this.container.appendChild(element);
    this.notifications.set(notification.id, { ...notification, element });
    
    // Trigger entrance animation
    requestAnimationFrame(() => {
      element.classList.add('show');
    });
    
    // Play sound and vibration
    this.playNotificationEffects(notification);
    
    // Auto-dismiss if not persistent
    if (!notification.persistent && notification.duration > 0) {
      setTimeout(() => {
        this.dismiss(notification.id);
      }, notification.duration);
    }
    
    // Emit event
    this.emitNotificationEvent('shown', notification);
  }
  
  createNotificationElement(notification) {
    const element = document.createElement('div');
    element.className = `notification notification-${notification.type} priority-${notification.priority}`;
    element.setAttribute('data-notification-id', notification.id);
    element.setAttribute('role', 'alert');
    element.setAttribute('aria-live', notification.type === 'error' ? 'assertive' : 'polite');
    
    const iconHtml = notification.icon ? `<i class="${notification.icon} notification-icon"></i>` : '';
    const titleHtml = notification.title ? `<div class="notification-title">${notification.title}</div>` : '';
    const actionsHtml = this.createActionsHtml(notification.actions, notification.id);
    
    element.innerHTML = `
      <div class="notification-content">
        ${iconHtml}
        <div class="notification-body">
          ${titleHtml}
          <div class="notification-message">${notification.message}</div>
        </div>
      </div>
      <div class="notification-controls">
        ${actionsHtml}
        <button class="notification-close" aria-label="Close notification" data-dismiss="${notification.id}">
          <i class="fas fa-times"></i>
        </button>
      </div>
      ${!notification.persistent ? `<div class="notification-progress"></div>` : ''}
    `;
    
    // Add event listeners
    this.setupNotificationEventListeners(element, notification);
    
    return element;
  }
  
  createActionsHtml(actions, notificationId) {
    if (!actions || actions.length === 0) return '';
    
    return actions.map(action => `
      <button class="notification-action btn btn-sm btn-outline-${action.style || 'primary'}" 
              data-action="${action.id}" 
              data-notification="${notificationId}">
        ${action.icon ? `<i class="${action.icon}"></i>` : ''}
        ${action.label}
      </button>
    `).join('');
  }
  
  setupNotificationEventListeners(element, notification) {
    // Close button
    const closeBtn = element.querySelector('.notification-close');
    if (closeBtn) {
      closeBtn.addEventListener('click', () => {
        this.dismiss(notification.id);
      });
    }
    
    // Action buttons
    const actionBtns = element.querySelectorAll('.notification-action');
    actionBtns.forEach(btn => {
      btn.addEventListener('click', (e) => {
        const actionId = e.target.getAttribute('data-action');
        this.handleNotificationAction(notification.id, actionId);
      });
    });
    
    // Click to dismiss (if enabled)
    if (notification.clickToDismiss !== false) {
      element.addEventListener('click', (e) => {
        if (!e.target.closest('.notification-controls')) {
          this.dismiss(notification.id);
        }
      });
    }
    
    // Progress bar animation
    if (!notification.persistent && notification.duration > 0) {
      const progressBar = element.querySelector('.notification-progress');
      if (progressBar) {
        progressBar.style.animationDuration = `${notification.duration}ms`;
      }
    }
  }
  
  dismiss(id, reason = 'user') {
    const notification = this.notifications.get(id);
    if (!notification) return;
    
    const element = notification.element;
    
    // Add exit animation
    element.classList.add('dismissing');
    
    setTimeout(() => {
      if (element.parentNode) {
        element.parentNode.removeChild(element);
      }
      this.notifications.delete(id);
      
      // Process queue
      this.processQueue();
      
      // Emit event
      this.emitNotificationEvent('dismissed', notification, { reason });
    }, 300);
  }
  
  dismissAll(type = null) {
    const toRemove = [];
    
    this.notifications.forEach((notification, id) => {
      if (!type || notification.type === type) {
        toRemove.push(id);
      }
    });
    
    toRemove.forEach(id => this.dismiss(id, 'dismiss-all'));
  }
  
  processQueue() {
    while (this.queue.length > 0 && this.notifications.size < this.options.maxNotifications) {
      const notification = this.queue.shift();
      this.displayNotification(notification);
    }
  }
  
  handleNotificationAction(notificationId, actionId) {
    const notification = this.notifications.get(notificationId);
    if (!notification) return;
    
    const action = notification.actions.find(a => a.id === actionId);
    if (!action) return;
    
    // Execute action handler
    if (typeof action.handler === 'function') {
      action.handler(notification, action);
    }
    
    // Emit action event
    this.emitNotificationEvent('action', notification, { action });
    
    // Auto-dismiss if specified
    if (action.dismissOnClick !== false) {
      this.dismiss(notificationId, 'action');
    }
  }
  
  playNotificationEffects(notification) {
    // Play sound
    if (this.soundEnabled && notification.sound !== false) {
      this.playSound(notification.type);
    }
    
    // Vibrate
    if (this.vibrationEnabled && notification.vibrate !== false && 'vibrate' in navigator) {
      const pattern = this.getVibrationPattern(notification.type);
      navigator.vibrate(pattern);
    }
  }
  
  playSound(type) {
    try {
      const audio = new Audio();
      audio.volume = 0.3;
      
      switch (type) {
        case 'success':
          audio.src = '/static/sounds/success.mp3';
          break;
        case 'error':
          audio.src = '/static/sounds/error.mp3';
          break;
        case 'warning':
          audio.src = '/static/sounds/warning.mp3';
          break;
        default:
          audio.src = '/static/sounds/notification.mp3';
      }
      
      audio.play().catch(() => {
        // Ignore audio play errors (user interaction required)
      });
    } catch (error) {
      console.warn('Could not play notification sound:', error);
    }
  }
  
  getVibrationPattern(type) {
    switch (type) {
      case 'success':
        return [100, 50, 100];
      case 'error':
        return [200, 100, 200, 100, 200];
      case 'warning':
        return [150, 75, 150];
      default:
        return [100];
    }
  }
  
  // Convenience methods
  success(message, options = {}) {
    return this.show(message, 'success', options);
  }
  
  error(message, options = {}) {
    return this.show(message, 'error', { persistent: true, ...options });
  }
  
  warning(message, options = {}) {
    return this.show(message, 'warning', options);
  }
  
  info(message, options = {}) {
    return this.show(message, 'info', options);
  }
  
  // Utility methods
  generateId() {
    return `notification-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
  }
  
  sanitizeMessage(message) {
    const div = document.createElement('div');
    div.textContent = message;
    return div.innerHTML;
  }
  
  validateType(type) {
    const validTypes = ['success', 'error', 'warning', 'info'];
    return validTypes.includes(type) ? type : 'info';
  }
  
  getDurationForType(type) {
    const durations = {
      success: 4000,
      error: 0, // Persistent
      warning: 6000,
      info: 5000
    };
    return durations[type] ?? this.options.defaultDuration;
  }
  
  isPersistentType(type) {
    return this.options.persistentTypes.includes(type);
  }
  
  getIconForType(type) {
    const icons = {
      success: 'fas fa-check-circle',
      error: 'fas fa-exclamation-circle',
      warning: 'fas fa-exclamation-triangle',
      info: 'fas fa-info-circle'
    };
    return icons[type] || icons.info;
  }
  
  emitNotificationEvent(eventType, notification, data = {}) {
    const event = new CustomEvent(`notification:${eventType}`, {
      detail: {
        notification,
        timestamp: Date.now(),
        ...data
      }
    });
    
    document.dispatchEvent(event);
    
    // Also emit on SnashApp events if available
    if (window.SnashApp && window.SnashApp.events) {
      window.SnashApp.events.dispatchEvent(event);
    }
  }
  
  updateSettings(settings) {
    if (typeof settings.soundEnabled === 'boolean') {
      this.soundEnabled = settings.soundEnabled;
    }
    if (typeof settings.vibrationEnabled === 'boolean') {
      this.vibrationEnabled = settings.vibrationEnabled;
    }
    
    this.saveSettings();
  }
  
  getStats() {
    return {
      active: this.notifications.size,
      queued: this.queue.length,
      total: this.notifications.size + this.queue.length
    };
  }
  
  clear() {
    this.dismissAll();
    this.queue = [];
  }
}

// ===== NOTIFICATION CENTER =====

class NotificationCenter {
  constructor() {
    this.notifications = [];
    this.maxHistory = 100;
    this.unreadCount = 0;
    
    this.init();
  }
  
  init() {
    this.loadHistory();
    this.setupEventListeners();
    this.updateBadge();
  }
  
  setupEventListeners() {
    // Listen for new notifications
    document.addEventListener('notification:shown', (e) => {
      this.addToHistory(e.detail.notification);
    });
    
    // Setup notification center toggle
    const toggle = document.getElementById('notification-center-toggle');
    if (toggle) {
      toggle.addEventListener('click', () => {
        this.toggle();
      });
    }
  }
  
  addToHistory(notification) {
    const historyItem = {
      ...notification,
      read: false,
      receivedAt: Date.now()
    };
    
    this.notifications.unshift(historyItem);
    
    // Limit history size
    if (this.notifications.length > this.maxHistory) {
      this.notifications = this.notifications.slice(0, this.maxHistory);
    }
    
    this.unreadCount++;
    this.updateBadge();
    this.saveHistory();
  }
  
  markAsRead(id) {
    const notification = this.notifications.find(n => n.id === id);
    if (notification && !notification.read) {
      notification.read = true;
      this.unreadCount = Math.max(0, this.unreadCount - 1);
      this.updateBadge();
      this.saveHistory();
    }
  }
  
  markAllAsRead() {
    this.notifications.forEach(n => n.read = true);
    this.unreadCount = 0;
    this.updateBadge();
    this.saveHistory();
  }
  
  updateBadge() {
    const badge = document.querySelector('.notification-badge');
    if (badge) {
      if (this.unreadCount > 0) {
        badge.textContent = this.unreadCount > 99 ? '99+' : this.unreadCount;
        badge.style.display = 'inline-block';
      } else {
        badge.style.display = 'none';
      }
    }
  }
  
  toggle() {
    const center = document.getElementById('notification-center');
    if (center) {
      center.classList.toggle('show');
      if (center.classList.contains('show')) {
        this.render();
      }
    }
  }
  
  render() {
    const container = document.getElementById('notification-center-list');
    if (!container) return;
    
    container.innerHTML = '';
    
    if (this.notifications.length === 0) {
      container.innerHTML = `
        <div class="notification-center-empty">
          <i class="fas fa-bell-slash"></i>
          <p>No notifications</p>
        </div>
      `;
      return;
    }
    
    this.notifications.forEach(notification => {
      const item = this.createHistoryItem(notification);
      container.appendChild(item);
    });
  }
  
  createHistoryItem(notification) {
    const item = document.createElement('div');
    item.className = `notification-history-item ${notification.read ? 'read' : 'unread'}`;
    item.setAttribute('data-notification-id', notification.id);
    
    const timeAgo = this.formatTimeAgo(notification.receivedAt);
    const icon = notification.icon || this.getIconForType(notification.type);
    
    item.innerHTML = `
      <div class="notification-history-content">
        <div class="notification-history-header">
          <i class="${icon}"></i>
          <span class="notification-history-type">${notification.type}</span>
          <span class="notification-history-time">${timeAgo}</span>
        </div>
        <div class="notification-history-message">${notification.message}</div>
      </div>
      <div class="notification-history-actions">
        <button class="btn btn-sm btn-outline-secondary mark-read" data-id="${notification.id}">
          <i class="fas fa-check"></i>
        </button>
      </div>
    `;
    
    // Add event listeners
    const markReadBtn = item.querySelector('.mark-read');
    if (markReadBtn) {
      markReadBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        this.markAsRead(notification.id);
        item.classList.add('read');
        item.classList.remove('unread');
      });
    }
    
    return item;
  }
  
  formatTimeAgo(timestamp) {
    const now = Date.now();
    const diff = now - timestamp;
    const minutes = Math.floor(diff / 60000);
    const hours = Math.floor(diff / 3600000);
    const days = Math.floor(diff / 86400000);
    
    if (days > 0) return `${days}d ago`;
    if (hours > 0) return `${hours}h ago`;
    if (minutes > 0) return `${minutes}m ago`;
    return 'Just now';
  }
  
  getIconForType(type) {
    const icons = {
      success: 'fas fa-check-circle',
      error: 'fas fa-exclamation-circle',
      warning: 'fas fa-exclamation-triangle',
      info: 'fas fa-info-circle'
    };
    return icons[type] || icons.info;
  }
  
  loadHistory() {
    try {
      const history = localStorage.getItem('snash-notification-history');
      if (history) {
        const data = JSON.parse(history);
        this.notifications = data.notifications || [];
        this.unreadCount = data.unreadCount || 0;
      }
    } catch (error) {
      console.warn('Could not load notification history:', error);
    }
  }
  
  saveHistory() {
    try {
      const data = {
        notifications: this.notifications,
        unreadCount: this.unreadCount,
        lastUpdated: Date.now()
      };
      localStorage.setItem('snash-notification-history', JSON.stringify(data));
    } catch (error) {
      console.warn('Could not save notification history:', error);
    }
  }
  
  clear() {
    this.notifications = [];
    this.unreadCount = 0;
    this.updateBadge();
    this.saveHistory();
  }
}

// ===== INITIALIZATION =====

let notificationManager;
let notificationCenter;

function initializeNotificationSystem() {
  // Create notification manager
  notificationManager = new AdvancedNotificationManager();
  
  // Create notification center
  notificationCenter = new NotificationCenter();
  
  // Make globally available
  window.notificationManager = notificationManager;
  window.notificationCenter = notificationCenter;
  
  // Add to SnashApp if available
  if (window.SnashApp) {
    window.SnashApp.modules.notifications = notificationManager;
    window.SnashApp.modules.notificationCenter = notificationCenter;
  }
  
  console.log('Notification system initialized');
}

// Initialize when DOM is ready
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initializeNotificationSystem);
} else {
  initializeNotificationSystem();
}

// ===== EXPORTS =====

if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    AdvancedNotificationManager,
    NotificationCenter
  };
}

console.log('Connect by Snash - Notification System Module Loaded');