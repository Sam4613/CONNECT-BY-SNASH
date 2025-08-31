// ===== THEME MANAGEMENT =====
// Connect by Snash - Theme Management System
// Handles light/dark/auto themes with smooth transitions

class ThemeManager {
  constructor() {
    this.themes = ['light', 'dark', 'auto'];
    this.currentTheme = this.getStoredTheme() || 'auto';
    this.mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
    this.transitionDuration = 300; // ms
    
    this.init();
  }
  
  init() {
    // Apply initial theme
    this.applyTheme(this.currentTheme, false);
    
    // Listen for system theme changes
    this.mediaQuery.addEventListener('change', (e) => {
      if (this.currentTheme === 'auto') {
        this.applyTheme('auto', true);
      }
    });
    
    // Set up theme toggle buttons
    this.setupThemeToggles();
    
    // Set up theme selector dropdowns
    this.setupThemeSelectors();
    
    console.log('Theme Manager initialized with theme:', this.currentTheme);
  }
  
  getStoredTheme() {
    try {
      return localStorage.getItem('snash-theme');
    } catch (error) {
      console.warn('Could not access localStorage for theme:', error);
      return null;
    }
  }
  
  setStoredTheme(theme) {
    try {
      localStorage.setItem('snash-theme', theme);
    } catch (error) {
      console.warn('Could not save theme to localStorage:', error);
    }
  }
  
  getSystemTheme() {
    return this.mediaQuery.matches ? 'dark' : 'light';
  }
  
  getEffectiveTheme(theme = this.currentTheme) {
    if (theme === 'auto') {
      return this.getSystemTheme();
    }
    return theme;
  }
  
  applyTheme(theme, animate = true) {
    const effectiveTheme = this.getEffectiveTheme(theme);
    const root = document.documentElement;
    
    // Add transition class for smooth animation
    if (animate) {
      root.classList.add('theme-transition');
      setTimeout(() => {
        root.classList.remove('theme-transition');
      }, this.transitionDuration);
    }
    
    // Set theme attribute
    root.setAttribute('data-theme', effectiveTheme);
    
    // Update theme color meta tag for mobile browsers
    this.updateThemeColorMeta(effectiveTheme);
    
    // Update theme toggle icons
    this.updateThemeToggles(theme, effectiveTheme);
    
    // Update theme selectors
    this.updateThemeSelectors(theme);
    
    // Store theme preference
    this.currentTheme = theme;
    this.setStoredTheme(theme);
    
    // Emit theme change event
    this.emitThemeChangeEvent(theme, effectiveTheme);
    
    console.log(`Theme applied: ${theme} (effective: ${effectiveTheme})`);
  }
  
  updateThemeColorMeta(effectiveTheme) {
    let metaThemeColor = document.querySelector('meta[name="theme-color"]');
    
    if (!metaThemeColor) {
      metaThemeColor = document.createElement('meta');
      metaThemeColor.name = 'theme-color';
      document.head.appendChild(metaThemeColor);
    }
    
    // Set theme color based on CSS custom properties
    const color = effectiveTheme === 'dark' ? '#1a1a1a' : '#ffffff';
    metaThemeColor.content = color;
  }
  
  setupThemeToggles() {
    const toggles = document.querySelectorAll('[data-theme-toggle]');
    
    toggles.forEach(toggle => {
      toggle.addEventListener('click', (e) => {
        e.preventDefault();
        this.toggleTheme();
      });
    });
  }
  
  setupThemeSelectors() {
    const selectors = document.querySelectorAll('[data-theme-selector]');
    
    selectors.forEach(selector => {
      // Populate options if empty
      if (selector.children.length === 0) {
        this.populateThemeSelector(selector);
      }
      
      selector.addEventListener('change', (e) => {
        const selectedTheme = e.target.value;
        if (this.themes.includes(selectedTheme)) {
          this.setTheme(selectedTheme);
        }
      });
    });
  }
  
  populateThemeSelector(selector) {
    const options = [
      { value: 'light', label: 'Light', icon: 'fas fa-sun' },
      { value: 'dark', label: 'Dark', icon: 'fas fa-moon' },
      { value: 'auto', label: 'Auto', icon: 'fas fa-adjust' }
    ];
    
    options.forEach(option => {
      const optionElement = document.createElement('option');
      optionElement.value = option.value;
      optionElement.textContent = option.label;
      selector.appendChild(optionElement);
    });
  }
  
  updateThemeToggles(theme, effectiveTheme) {
    const toggles = document.querySelectorAll('[data-theme-toggle]');
    
    toggles.forEach(toggle => {
      const icon = toggle.querySelector('i');
      if (icon) {
        // Update icon based on effective theme
        icon.className = effectiveTheme === 'dark' ? 'fas fa-sun' : 'fas fa-moon';
      }
      
      // Update title/tooltip
      const nextTheme = effectiveTheme === 'dark' ? 'light' : 'dark';
      toggle.title = `Switch to ${nextTheme} theme`;
      
      // Update aria-label for accessibility
      toggle.setAttribute('aria-label', `Switch to ${nextTheme} theme`);
    });
  }
  
  updateThemeSelectors(theme) {
    const selectors = document.querySelectorAll('[data-theme-selector]');
    
    selectors.forEach(selector => {
      selector.value = theme;
    });
  }
  
  toggleTheme() {
    const effectiveTheme = this.getEffectiveTheme();
    const nextTheme = effectiveTheme === 'dark' ? 'light' : 'dark';
    this.setTheme(nextTheme);
  }
  
  setTheme(theme) {
    if (!this.themes.includes(theme)) {
      console.warn(`Invalid theme: ${theme}`);
      return;
    }
    
    this.applyTheme(theme, true);
  }
  
  getCurrentTheme() {
    return this.currentTheme;
  }
  
  getEffectiveCurrentTheme() {
    return this.getEffectiveTheme();
  }
  
  emitThemeChangeEvent(theme, effectiveTheme) {
    const event = new CustomEvent('theme:changed', {
      detail: {
        theme,
        effectiveTheme,
        previousTheme: this.previousTheme,
        timestamp: Date.now()
      }
    });
    
    document.dispatchEvent(event);
    
    // Also emit on SnashApp events if available
    if (window.SnashApp && window.SnashApp.events) {
      window.SnashApp.events.dispatchEvent(event);
    }
    
    this.previousTheme = theme;
  }
  
  // Utility method to check if dark theme is active
  isDarkTheme() {
    return this.getEffectiveTheme() === 'dark';
  }
  
  // Utility method to check if light theme is active
  isLightTheme() {
    return this.getEffectiveTheme() === 'light';
  }
  
  // Method to get theme-aware colors
  getThemeColor(colorName) {
    const root = document.documentElement;
    const computedStyle = getComputedStyle(root);
    return computedStyle.getPropertyValue(`--color-${colorName}`).trim();
  }
  
  // Method to set custom theme colors
  setThemeColor(colorName, value) {
    const root = document.documentElement;
    root.style.setProperty(`--color-${colorName}`, value);
  }
  
  // Method to reset custom theme colors
  resetThemeColors() {
    const root = document.documentElement;
    const customProperties = Array.from(root.style).filter(prop => 
      prop.startsWith('--color-')
    );
    
    customProperties.forEach(prop => {
      root.style.removeProperty(prop);
    });
  }
}

// ===== THEME UTILITIES =====

class ThemeUtils {
  static getContrastColor(hexColor) {
    // Convert hex to RGB
    const r = parseInt(hexColor.slice(1, 3), 16);
    const g = parseInt(hexColor.slice(3, 5), 16);
    const b = parseInt(hexColor.slice(5, 7), 16);
    
    // Calculate luminance
    const luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
    
    // Return black or white based on luminance
    return luminance > 0.5 ? '#000000' : '#ffffff';
  }
  
  static hexToRgb(hex) {
    const result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
    return result ? {
      r: parseInt(result[1], 16),
      g: parseInt(result[2], 16),
      b: parseInt(result[3], 16)
    } : null;
  }
  
  static rgbToHex(r, g, b) {
    return '#' + [r, g, b].map(x => {
      const hex = x.toString(16);
      return hex.length === 1 ? '0' + hex : hex;
    }).join('');
  }
  
  static adjustBrightness(hexColor, percent) {
    const rgb = this.hexToRgb(hexColor);
    if (!rgb) return hexColor;
    
    const adjust = (color) => {
      const adjusted = Math.round(color * (1 + percent / 100));
      return Math.max(0, Math.min(255, adjusted));
    };
    
    return this.rgbToHex(
      adjust(rgb.r),
      adjust(rgb.g),
      adjust(rgb.b)
    );
  }
  
  static getThemePreference() {
    // Check for saved preference
    const saved = localStorage.getItem('snash-theme');
    if (saved) return saved;
    
    // Check for system preference
    if (window.matchMedia('(prefers-color-scheme: dark)').matches) {
      return 'dark';
    }
    
    return 'light';
  }
}

// ===== THEME ANIMATIONS =====

class ThemeAnimations {
  static addTransitionStyles() {
    const style = document.createElement('style');
    style.textContent = `
      .theme-transition,
      .theme-transition *,
      .theme-transition *:before,
      .theme-transition *:after {
        transition: background-color 0.3s ease,
                   border-color 0.3s ease,
                   color 0.3s ease,
                   fill 0.3s ease,
                   stroke 0.3s ease,
                   box-shadow 0.3s ease !important;
      }
      
      .theme-transition .card,
      .theme-transition .modal-content,
      .theme-transition .dropdown-menu {
        transition: background-color 0.3s ease,
                   border-color 0.3s ease,
                   box-shadow 0.3s ease !important;
      }
    `;
    
    document.head.appendChild(style);
  }
  
  static createThemeTransition(element, duration = 300) {
    element.style.transition = `all ${duration}ms ease`;
    
    setTimeout(() => {
      element.style.transition = '';
    }, duration);
  }
}

// ===== INITIALIZATION =====

// Initialize theme manager when DOM is ready
let themeManager;

function initializeThemeManager() {
  // Add transition styles
  ThemeAnimations.addTransitionStyles();
  
  // Create theme manager instance
  themeManager = new ThemeManager();
  
  // Make globally available
  window.themeManager = themeManager;
  window.ThemeUtils = ThemeUtils;
  window.ThemeAnimations = ThemeAnimations;
  
  // Add to SnashApp if available
  if (window.SnashApp) {
    window.SnashApp.modules.theme = themeManager;
  }
  
  console.log('Theme system initialized');
}

// Initialize immediately if DOM is ready, otherwise wait
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initializeThemeManager);
} else {
  initializeThemeManager();
}

// ===== EXPORTS =====

if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    ThemeManager,
    ThemeUtils,
    ThemeAnimations
  };
}

console.log('Connect by Snash - Theme Management Module Loaded');