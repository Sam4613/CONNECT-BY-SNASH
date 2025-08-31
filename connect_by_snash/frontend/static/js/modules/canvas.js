// ===== CANVAS MODULE =====
// Connect by Snash - Canvas Management for Workflow Builder
// Handles canvas operations, zoom, pan, and visual interactions

class CanvasManager {
  constructor(options = {}) {
    this.options = {
      canvasId: options.canvasId || 'workflow-canvas',
      minimapId: options.minimapId || 'minimap',
      gridSize: options.gridSize || 20,
      maxZoom: options.maxZoom || 3,
      minZoom: options.minZoom || 0.1,
      zoomStep: options.zoomStep || 0.1,
      panSpeed: options.panSpeed || 1,
      ...options
    };
    
    this.canvas = null;
    this.svg = null;
    this.mainGroup = null;
    this.minimap = null;
    this.minimapSvg = null;
    
    this.zoom = 1;
    this.pan = { x: 0, y: 0 };
    this.canvasSize = { width: 0, height: 0 };
    this.contentBounds = { minX: 0, minY: 0, maxX: 0, maxY: 0 };
    
    this.isDragging = false;
    this.dragStart = { x: 0, y: 0 };
    this.lastPan = { x: 0, y: 0 };
    
    this.zoomBehavior = null;
    this.observers = new Set();
    
    this.init();
  }
  
  init() {
    this.setupCanvas();
    this.setupMinimap();
    this.setupEventListeners();
    this.updateCanvasSize();
    
    console.log('Canvas Manager initialized');
  }
  
  setupCanvas() {
    this.canvas = document.getElementById(this.options.canvasId);
    if (!this.canvas) {
      console.error('Canvas element not found:', this.options.canvasId);
      return;
    }
    
    // Create main SVG
    this.svg = d3.select(this.canvas)
      .append('svg')
      .attr('width', '100%')
      .attr('height', '100%')
      .attr('class', 'workflow-svg');
    
    // Create definitions for patterns, gradients, and markers
    this.createDefs();
    
    // Create main group for zoom/pan transformations
    this.mainGroup = this.svg.append('g')
      .attr('class', 'main-group');
    
    // Add grid background
    this.addGridBackground();
    
    // Setup zoom behavior
    this.setupZoomBehavior();
    
    // Create layer groups
    this.createLayers();
  }
  
  createDefs() {
    const defs = this.svg.append('defs');
    
    // Grid pattern
    const gridPattern = defs.append('pattern')
      .attr('id', 'grid-pattern')
      .attr('width', this.options.gridSize)
      .attr('height', this.options.gridSize)
      .attr('patternUnits', 'userSpaceOnUse');
    
    gridPattern.append('path')
      .attr('d', `M ${this.options.gridSize} 0 L 0 0 0 ${this.options.gridSize}`)
      .attr('fill', 'none')
      .attr('stroke', 'var(--grid-color, #e0e0e0)')
      .attr('stroke-width', 0.5)
      .attr('opacity', 0.5);
    
    // Major grid pattern (every 5th line)
    const majorGridPattern = defs.append('pattern')
      .attr('id', 'major-grid-pattern')
      .attr('width', this.options.gridSize * 5)
      .attr('height', this.options.gridSize * 5)
      .attr('patternUnits', 'userSpaceOnUse');
    
    majorGridPattern.append('path')
      .attr('d', `M ${this.options.gridSize * 5} 0 L 0 0 0 ${this.options.gridSize * 5}`)
      .attr('fill', 'none')
      .attr('stroke', 'var(--grid-major-color, #d0d0d0)')
      .attr('stroke-width', 1)
      .attr('opacity', 0.3);
    
    // Arrow markers for connections
    const arrowMarker = defs.append('marker')
      .attr('id', 'arrowhead')
      .attr('viewBox', '0 -5 10 10')
      .attr('refX', 8)
      .attr('refY', 0)
      .attr('markerWidth', 6)
      .attr('markerHeight', 6)
      .attr('orient', 'auto')
      .attr('markerUnits', 'strokeWidth');
    
    arrowMarker.append('path')
      .attr('d', 'M0,-5L10,0L0,5')
      .attr('fill', 'var(--connection-color, #666)');
    
    // Selected arrow marker
    const selectedArrowMarker = defs.append('marker')
      .attr('id', 'arrowhead-selected')
      .attr('viewBox', '0 -5 10 10')
      .attr('refX', 8)
      .attr('refY', 0)
      .attr('markerWidth', 6)
      .attr('markerHeight', 6)
      .attr('orient', 'auto')
      .attr('markerUnits', 'strokeWidth');
    
    selectedArrowMarker.append('path')
      .attr('d', 'M0,-5L10,0L0,5')
      .attr('fill', 'var(--connection-selected-color, #007bff)');
    
    // Gradient for node shadows
    const shadowGradient = defs.append('filter')
      .attr('id', 'drop-shadow')
      .attr('x', '-50%')
      .attr('y', '-50%')
      .attr('width', '200%')
      .attr('height', '200%');
    
    shadowGradient.append('feDropShadow')
      .attr('dx', 2)
      .attr('dy', 2)
      .attr('stdDeviation', 3)
      .attr('flood-color', 'rgba(0,0,0,0.3)');
  }
  
  addGridBackground() {
    // Add both grid patterns
    this.mainGroup.append('rect')
      .attr('class', 'grid-background')
      .attr('x', -10000)
      .attr('y', -10000)
      .attr('width', 20000)
      .attr('height', 20000)
      .attr('fill', 'url(#grid-pattern)');
    
    this.mainGroup.append('rect')
      .attr('class', 'major-grid-background')
      .attr('x', -10000)
      .attr('y', -10000)
      .attr('width', 20000)
      .attr('height', 20000)
      .attr('fill', 'url(#major-grid-pattern)');
  }
  
  setupZoomBehavior() {
    this.zoomBehavior = d3.zoom()
      .scaleExtent([this.options.minZoom, this.options.maxZoom])
      .on('zoom', (event) => {
        this.handleZoom(event);
      })
      .on('start', (event) => {
        this.handleZoomStart(event);
      })
      .on('end', (event) => {
        this.handleZoomEnd(event);
      });
    
    this.svg.call(this.zoomBehavior);
    
    // Disable double-click zoom
    this.svg.on('dblclick.zoom', null);
  }
  
  handleZoom(event) {
    const { transform } = event;
    
    this.zoom = transform.k;
    this.pan = { x: transform.x, y: transform.y };
    
    // Apply transform to main group
    this.mainGroup.attr('transform', transform);
    
    // Update grid opacity based on zoom level
    this.updateGridVisibility();
    
    // Update minimap
    this.updateMinimap();
    
    // Notify observers
    this.notifyObservers('zoom', { zoom: this.zoom, pan: this.pan });
  }
  
  handleZoomStart(event) {
    this.canvas.style.cursor = 'grabbing';
  }
  
  handleZoomEnd(event) {
    this.canvas.style.cursor = 'default';
  }
  
  updateGridVisibility() {
    const gridOpacity = Math.min(1, Math.max(0, (this.zoom - 0.3) / 0.7));
    const majorGridOpacity = Math.min(1, Math.max(0, (this.zoom - 0.1) / 0.4));
    
    this.mainGroup.select('.grid-background')
      .attr('opacity', gridOpacity);
    
    this.mainGroup.select('.major-grid-background')
      .attr('opacity', majorGridOpacity);
  }
  
  createLayers() {
    // Create ordered layers for proper z-index
    this.layers = {
      background: this.mainGroup.append('g').attr('class', 'background-layer'),
      connections: this.mainGroup.append('g').attr('class', 'connections-layer'),
      nodes: this.mainGroup.append('g').attr('class', 'nodes-layer'),
      selection: this.mainGroup.append('g').attr('class', 'selection-layer'),
      overlay: this.mainGroup.append('g').attr('class', 'overlay-layer')
    };
  }
  
  setupMinimap() {
    this.minimap = document.getElementById(this.options.minimapId);
    if (!this.minimap) return;
    
    this.minimapSvg = d3.select(this.minimap)
      .append('svg')
      .attr('width', '100%')
      .attr('height', '100%')
      .attr('class', 'minimap-svg');
    
    // Minimap background
    this.minimapSvg.append('rect')
      .attr('class', 'minimap-background')
      .attr('width', '100%')
      .attr('height', '100%')
      .attr('fill', 'var(--minimap-bg, #f8f9fa)')
      .attr('stroke', 'var(--border-color, #dee2e6)');
    
    // Viewport indicator
    this.viewportIndicator = this.minimapSvg.append('rect')
      .attr('class', 'viewport-indicator')
      .attr('fill', 'none')
      .attr('stroke', 'var(--primary-color, #007bff)')
      .attr('stroke-width', 2)
      .attr('opacity', 0.7);
    
    // Minimap content group
    this.minimapContent = this.minimapSvg.append('g')
      .attr('class', 'minimap-content');
    
    // Setup minimap interactions
    this.setupMinimapInteractions();
  }
  
  setupMinimapInteractions() {
    if (!this.minimapSvg) return;
    
    const drag = d3.drag()
      .on('start', (event) => {
        this.isDragging = true;
      })
      .on('drag', (event) => {
        this.handleMinimapDrag(event);
      })
      .on('end', (event) => {
        this.isDragging = false;
      });
    
    this.minimapSvg.call(drag);
    
    // Click to center
    this.minimapSvg.on('click', (event) => {
      if (!this.isDragging) {
        this.handleMinimapClick(event);
      }
    });
  }
  
  handleMinimapDrag(event) {
    const minimapRect = this.minimap.getBoundingClientRect();
    const canvasRect = this.canvas.getBoundingClientRect();
    
    const minimapScale = this.getMinimapScale();
    
    const deltaX = -event.dx / minimapScale;
    const deltaY = -event.dy / minimapScale;
    
    this.panBy(deltaX, deltaY);
  }
  
  handleMinimapClick(event) {
    const minimapRect = this.minimap.getBoundingClientRect();
    const canvasRect = this.canvas.getBoundingClientRect();
    
    const minimapScale = this.getMinimapScale();
    
    const clickX = (event.clientX - minimapRect.left) / minimapScale;
    const clickY = (event.clientY - minimapRect.top) / minimapScale;
    
    this.centerOn(clickX, clickY);
  }
  
  setupEventListeners() {
    // Window resize
    window.addEventListener('resize', () => {
      this.updateCanvasSize();
    });
    
    // Keyboard shortcuts
    document.addEventListener('keydown', (e) => {
      this.handleKeyboard(e);
    });
    
    // Mouse wheel for zoom (with Ctrl)
    this.canvas.addEventListener('wheel', (e) => {
      if (e.ctrlKey || e.metaKey) {
        e.preventDefault();
        this.handleWheelZoom(e);
      }
    });
  }
  
  handleKeyboard(event) {
    if (event.target.tagName === 'INPUT' || event.target.tagName === 'TEXTAREA') {
      return;
    }
    
    const panAmount = 50 / this.zoom;
    
    switch (event.key) {
      case 'ArrowUp':
        event.preventDefault();
        this.panBy(0, panAmount);
        break;
      case 'ArrowDown':
        event.preventDefault();
        this.panBy(0, -panAmount);
        break;
      case 'ArrowLeft':
        event.preventDefault();
        this.panBy(panAmount, 0);
        break;
      case 'ArrowRight':
        event.preventDefault();
        this.panBy(-panAmount, 0);
        break;
      case '+':
      case '=':
        if (event.ctrlKey || event.metaKey) {
          event.preventDefault();
          this.zoomIn();
        }
        break;
      case '-':
        if (event.ctrlKey || event.metaKey) {
          event.preventDefault();
          this.zoomOut();
        }
        break;
      case '0':
        if (event.ctrlKey || event.metaKey) {
          event.preventDefault();
          this.resetZoom();
        }
        break;
    }
  }
  
  handleWheelZoom(event) {
    const rect = this.canvas.getBoundingClientRect();
    const mouseX = event.clientX - rect.left;
    const mouseY = event.clientY - rect.top;
    
    const zoomFactor = event.deltaY > 0 ? 0.9 : 1.1;
    const newZoom = Math.max(this.options.minZoom, Math.min(this.options.maxZoom, this.zoom * zoomFactor));
    
    if (newZoom !== this.zoom) {
      this.zoomToPoint(newZoom, mouseX, mouseY);
    }
  }
  
  updateCanvasSize() {
    if (!this.canvas) return;
    
    const rect = this.canvas.getBoundingClientRect();
    this.canvasSize = {
      width: rect.width,
      height: rect.height
    };
    
    this.updateMinimap();
  }
  
  // ===== PUBLIC API =====
  
  zoomIn() {
    const newZoom = Math.min(this.options.maxZoom, this.zoom + this.options.zoomStep);
    this.setZoom(newZoom);
  }
  
  zoomOut() {
    const newZoom = Math.max(this.options.minZoom, this.zoom - this.options.zoomStep);
    this.setZoom(newZoom);
  }
  
  setZoom(zoom, centerX = null, centerY = null) {
    const clampedZoom = Math.max(this.options.minZoom, Math.min(this.options.maxZoom, zoom));
    
    if (centerX !== null && centerY !== null) {
      this.zoomToPoint(clampedZoom, centerX, centerY);
    } else {
      const centerX = this.canvasSize.width / 2;
      const centerY = this.canvasSize.height / 2;
      this.zoomToPoint(clampedZoom, centerX, centerY);
    }
  }
  
  zoomToPoint(zoom, pointX, pointY) {
    const transform = d3.zoomIdentity
      .translate(this.pan.x, this.pan.y)
      .scale(this.zoom);
    
    const newTransform = transform
      .translate((pointX - this.pan.x) / this.zoom, (pointY - this.pan.y) / this.zoom)
      .scale(zoom / this.zoom)
      .translate(-(pointX - this.pan.x) / this.zoom, -(pointY - this.pan.y) / this.zoom);
    
    this.svg.transition()
      .duration(200)
      .call(this.zoomBehavior.transform, newTransform);
  }
  
  resetZoom() {
    this.svg.transition()
      .duration(300)
      .call(this.zoomBehavior.transform, d3.zoomIdentity);
  }
  
  panBy(deltaX, deltaY) {
    const newPan = {
      x: this.pan.x + deltaX,
      y: this.pan.y + deltaY
    };
    
    this.setPan(newPan.x, newPan.y);
  }
  
  setPan(x, y) {
    const transform = d3.zoomIdentity
      .translate(x, y)
      .scale(this.zoom);
    
    this.svg.call(this.zoomBehavior.transform, transform);
  }
  
  centerOn(x, y) {
    const centerX = this.canvasSize.width / 2;
    const centerY = this.canvasSize.height / 2;
    
    const newPan = {
      x: centerX - x * this.zoom,
      y: centerY - y * this.zoom
    };
    
    this.svg.transition()
      .duration(300)
      .call(this.zoomBehavior.transform, 
        d3.zoomIdentity.translate(newPan.x, newPan.y).scale(this.zoom));
  }
  
  fitToContent(padding = 50) {
    this.updateContentBounds();
    
    if (this.contentBounds.maxX === this.contentBounds.minX) {
      this.resetZoom();
      return;
    }
    
    const contentWidth = this.contentBounds.maxX - this.contentBounds.minX;
    const contentHeight = this.contentBounds.maxY - this.contentBounds.minY;
    
    const scaleX = (this.canvasSize.width - padding * 2) / contentWidth;
    const scaleY = (this.canvasSize.height - padding * 2) / contentHeight;
    const scale = Math.min(scaleX, scaleY, this.options.maxZoom);
    
    const centerX = (this.contentBounds.minX + this.contentBounds.maxX) / 2;
    const centerY = (this.contentBounds.minY + this.contentBounds.maxY) / 2;
    
    const x = this.canvasSize.width / 2 - centerX * scale;
    const y = this.canvasSize.height / 2 - centerY * scale;
    
    this.svg.transition()
      .duration(500)
      .call(this.zoomBehavior.transform, 
        d3.zoomIdentity.translate(x, y).scale(scale));
  }
  
  updateContentBounds() {
    const nodes = this.layers.nodes.selectAll('.node');
    
    if (nodes.empty()) {
      this.contentBounds = { minX: 0, minY: 0, maxX: 0, maxY: 0 };
      return;
    }
    
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    
    nodes.each(function() {
      const transform = d3.select(this).attr('transform');
      const match = transform.match(/translate\(([^,]+),([^)]+)\)/);
      
      if (match) {
        const x = parseFloat(match[1]);
        const y = parseFloat(match[2]);
        
        minX = Math.min(minX, x);
        minY = Math.min(minY, y);
        maxX = Math.max(maxX, x + 200); // Assuming node width of 200
        maxY = Math.max(maxY, y + 80);  // Assuming node height of 80
      }
    });
    
    this.contentBounds = { minX, minY, maxX, maxY };
  }
  
  updateMinimap() {
    if (!this.minimapSvg) return;
    
    const minimapRect = this.minimap.getBoundingClientRect();
    const minimapScale = this.getMinimapScale();
    
    // Update viewport indicator
    const viewportWidth = this.canvasSize.width / this.zoom / minimapScale;
    const viewportHeight = this.canvasSize.height / this.zoom / minimapScale;
    const viewportX = -this.pan.x / this.zoom / minimapScale;
    const viewportY = -this.pan.y / this.zoom / minimapScale;
    
    this.viewportIndicator
      .attr('x', viewportX)
      .attr('y', viewportY)
      .attr('width', viewportWidth)
      .attr('height', viewportHeight);
    
    // Update minimap content
    this.updateMinimapContent(minimapScale);
  }
  
  getMinimapScale() {
    const minimapRect = this.minimap.getBoundingClientRect();
    this.updateContentBounds();
    
    const contentWidth = Math.max(this.contentBounds.maxX - this.contentBounds.minX, this.canvasSize.width);
    const contentHeight = Math.max(this.contentBounds.maxY - this.contentBounds.minY, this.canvasSize.height);
    
    const scaleX = minimapRect.width / contentWidth;
    const scaleY = minimapRect.height / contentHeight;
    
    return Math.min(scaleX, scaleY, 0.2); // Max scale of 0.2
  }
  
  updateMinimapContent(scale) {
    // Clear existing content
    this.minimapContent.selectAll('*').remove();
    
    // Copy nodes to minimap
    const nodes = this.layers.nodes.selectAll('.node');
    nodes.each((d, i, nodes) => {
      const node = d3.select(nodes[i]);
      const transform = node.attr('transform');
      const match = transform.match(/translate\(([^,]+),([^)]+)\)/);
      
      if (match) {
        const x = parseFloat(match[1]) * scale;
        const y = parseFloat(match[2]) * scale;
        
        this.minimapContent.append('rect')
          .attr('x', x)
          .attr('y', y)
          .attr('width', 200 * scale)
          .attr('height', 80 * scale)
          .attr('fill', 'var(--node-minimap-color, #007bff)')
          .attr('opacity', 0.7)
          .attr('rx', 4 * scale);
      }
    });
    
    // Copy connections to minimap
    const connections = this.layers.connections.selectAll('.connection path');
    connections.each((d, i, connections) => {
      const connection = d3.select(connections[i]);
      const path = connection.attr('d');
      
      if (path) {
        // Scale the path
        const scaledPath = this.scalePath(path, scale);
        
        this.minimapContent.append('path')
          .attr('d', scaledPath)
          .attr('fill', 'none')
          .attr('stroke', 'var(--connection-minimap-color, #666)')
          .attr('stroke-width', 1)
          .attr('opacity', 0.5);
      }
    });
  }
  
  scalePath(path, scale) {
    // Simple path scaling - this could be more sophisticated
    return path.replace(/([0-9.]+)/g, (match) => {
      return (parseFloat(match) * scale).toString();
    });
  }
  
  // ===== COORDINATE CONVERSION =====
  
  screenToWorld(screenX, screenY) {
    return {
      x: (screenX - this.pan.x) / this.zoom,
      y: (screenY - this.pan.y) / this.zoom
    };
  }
  
  worldToScreen(worldX, worldY) {
    return {
      x: worldX * this.zoom + this.pan.x,
      y: worldY * this.zoom + this.pan.y
    };
  }
  
  snapToGrid(x, y) {
    return {
      x: Math.round(x / this.options.gridSize) * this.options.gridSize,
      y: Math.round(y / this.options.gridSize) * this.options.gridSize
    };
  }
  
  // ===== LAYER ACCESS =====
  
  getLayer(name) {
    return this.layers[name];
  }
  
  // ===== OBSERVER PATTERN =====
  
  addObserver(callback) {
    this.observers.add(callback);
  }
  
  removeObserver(callback) {
    this.observers.delete(callback);
  }
  
  notifyObservers(event, data) {
    this.observers.forEach(callback => {
      try {
        callback(event, data);
      } catch (error) {
        console.error('Observer callback error:', error);
      }
    });
  }
  
  // ===== UTILITY METHODS =====
  
  getCanvasSize() {
    return { ...this.canvasSize };
  }
  
  getZoom() {
    return this.zoom;
  }
  
  getPan() {
    return { ...this.pan };
  }
  
  getContentBounds() {
    return { ...this.contentBounds };
  }
  
  // ===== CLEANUP =====
  
  destroy() {
    if (this.zoomBehavior) {
      this.svg.on('.zoom', null);
    }
    
    this.observers.clear();
    
    window.removeEventListener('resize', this.updateCanvasSize);
    document.removeEventListener('keydown', this.handleKeyboard);
    
    if (this.canvas) {
      this.canvas.removeEventListener('wheel', this.handleWheelZoom);
    }
  }
}

// ===== CANVAS UTILITIES =====

class CanvasUtils {
  static createSVGElement(tag, attributes = {}) {
    const element = document.createElementNS('http://www.w3.org/2000/svg', tag);
    
    Object.entries(attributes).forEach(([key, value]) => {
      element.setAttribute(key, value);
    });
    
    return element;
  }
  
  static getElementBounds(element) {
    try {
      return element.getBBox();
    } catch (error) {
      // Fallback for elements not in DOM
      return { x: 0, y: 0, width: 0, height: 0 };
    }
  }
  
  static calculateDistance(point1, point2) {
    const dx = point2.x - point1.x;
    const dy = point2.y - point1.y;
    return Math.sqrt(dx * dx + dy * dy);
  }
  
  static calculateAngle(point1, point2) {
    return Math.atan2(point2.y - point1.y, point2.x - point1.x);
  }
  
  static interpolatePoints(point1, point2, t) {
    return {
      x: point1.x + (point2.x - point1.x) * t,
      y: point1.y + (point2.y - point1.y) * t
    };
  }
  
  static createBezierPath(start, end, curvature = 0.5) {
    const dx = end.x - start.x;
    const controlPoint1 = {
      x: start.x + dx * curvature,
      y: start.y
    };
    const controlPoint2 = {
      x: end.x - dx * curvature,
      y: end.y
    };
    
    return `M ${start.x} ${start.y} C ${controlPoint1.x} ${controlPoint1.y} ${controlPoint2.x} ${controlPoint2.y} ${end.x} ${end.y}`;
  }
}

// ===== EXPORTS =====

if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    CanvasManager,
    CanvasUtils
  };
}

// Make globally available
window.CanvasManager = CanvasManager;
window.CanvasUtils = CanvasUtils;

console.log('Connect by Snash - Canvas Module Loaded');