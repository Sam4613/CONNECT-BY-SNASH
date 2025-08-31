// ===== WORKFLOW BUILDER MODULE =====
// Connect by Snash - Visual Workflow Builder
// Drag-and-drop interface for creating AI workflows

class WorkflowBuilder {
  constructor(options = {}) {
    this.options = {
      canvasId: options.canvasId || 'workflow-canvas',
      paletteId: options.paletteId || 'node-palette',
      propertiesId: options.propertiesId || 'properties-panel',
      minimapId: options.minimapId || 'minimap',
      gridSize: options.gridSize || 20,
      snapToGrid: options.snapToGrid !== false,
      maxZoom: options.maxZoom || 3,
      minZoom: options.minZoom || 0.1,
      ...options
    };
    
    this.canvas = null;
    this.svg = null;
    this.nodes = new Map();
    this.connections = new Map();
    this.selectedNode = null;
    this.selectedConnection = null;
    this.draggedNode = null;
    this.connectionStart = null;
    this.zoom = 1;
    this.pan = { x: 0, y: 0 };
    this.workflow = null;
    this.history = [];
    this.historyIndex = -1;
    this.isExecuting = false;
    
    this.init();
  }
  
  init() {
    this.setupCanvas();
    this.setupPalette();
    this.setupProperties();
    this.setupToolbar();
    this.setupEventListeners();
    this.setupKeyboardShortcuts();
    this.loadNodeTypes();
    
    console.log('Workflow Builder initialized');
  }
  
  setupCanvas() {
    this.canvas = document.getElementById(this.options.canvasId);
    if (!this.canvas) {
      console.error('Canvas element not found:', this.options.canvasId);
      return;
    }
    
    // Create SVG element
    this.svg = d3.select(this.canvas)
      .append('svg')
      .attr('width', '100%')
      .attr('height', '100%')
      .attr('class', 'workflow-svg');
    
    // Create defs for patterns and markers
    const defs = this.svg.append('defs');
    
    // Grid pattern
    const pattern = defs.append('pattern')
      .attr('id', 'grid')
      .attr('width', this.options.gridSize)
      .attr('height', this.options.gridSize)
      .attr('patternUnits', 'userSpaceOnUse');
    
    pattern.append('path')
      .attr('d', `M ${this.options.gridSize} 0 L 0 0 0 ${this.options.gridSize}`)
      .attr('fill', 'none')
      .attr('stroke', 'var(--grid-color, #e0e0e0)')
      .attr('stroke-width', 1);
    
    // Arrow marker
    defs.append('marker')
      .attr('id', 'arrowhead')
      .attr('viewBox', '0 -5 10 10')
      .attr('refX', 8)
      .attr('refY', 0)
      .attr('markerWidth', 6)
      .attr('markerHeight', 6)
      .attr('orient', 'auto')
      .append('path')
      .attr('d', 'M0,-5L10,0L0,5')
      .attr('fill', 'var(--connection-color, #666)');
    
    // Create main group for zoom/pan
    this.mainGroup = this.svg.append('g')
      .attr('class', 'main-group');
    
    // Add grid background
    this.mainGroup.append('rect')
      .attr('width', '100%')
      .attr('height', '100%')
      .attr('fill', 'url(#grid)')
      .attr('class', 'grid-background');
    
    // Create groups for different elements
    this.connectionsGroup = this.mainGroup.append('g').attr('class', 'connections');
    this.nodesGroup = this.mainGroup.append('g').attr('class', 'nodes');
    
    // Setup zoom behavior
    this.setupZoom();
  }
  
  setupZoom() {
    const zoom = d3.zoom()
      .scaleExtent([this.options.minZoom, this.options.maxZoom])
      .on('zoom', (event) => {
        this.zoom = event.transform.k;
        this.pan = { x: event.transform.x, y: event.transform.y };
        this.mainGroup.attr('transform', event.transform);
        this.updateMinimap();
      });
    
    this.svg.call(zoom);
    this.zoomBehavior = zoom;
  }
  
  setupPalette() {
    const palette = document.getElementById(this.options.paletteId);
    if (!palette) return;
    
    // Setup drag and drop from palette
    palette.addEventListener('dragstart', (e) => {
      if (e.target.classList.contains('palette-node')) {
        e.dataTransfer.setData('text/plain', e.target.dataset.nodeType);
        e.dataTransfer.effectAllowed = 'copy';
      }
    });
  }
  
  setupProperties() {
    this.propertiesPanel = document.getElementById(this.options.propertiesId);
    if (!this.propertiesPanel) return;
    
    // Setup property change handlers
    this.propertiesPanel.addEventListener('input', (e) => {
      if (this.selectedNode && e.target.name) {
        this.updateNodeProperty(this.selectedNode.id, e.target.name, e.target.value);
      }
    });
    
    this.propertiesPanel.addEventListener('change', (e) => {
      if (this.selectedNode && e.target.name) {
        this.updateNodeProperty(this.selectedNode.id, e.target.name, e.target.value);
      }
    });
  }
  
  setupToolbar() {
    // New workflow
    const newBtn = document.getElementById('workflow-new');
    if (newBtn) {
      newBtn.addEventListener('click', () => this.newWorkflow());
    }
    
    // Save workflow
    const saveBtn = document.getElementById('workflow-save');
    if (saveBtn) {
      saveBtn.addEventListener('click', () => this.saveWorkflow());
    }
    
    // Load workflow
    const loadBtn = document.getElementById('workflow-load');
    if (loadBtn) {
      loadBtn.addEventListener('click', () => this.loadWorkflow());
    }
    
    // Run workflow
    const runBtn = document.getElementById('workflow-run');
    if (runBtn) {
      runBtn.addEventListener('click', () => this.runWorkflow());
    }
    
    // Stop workflow
    const stopBtn = document.getElementById('workflow-stop');
    if (stopBtn) {
      stopBtn.addEventListener('click', () => this.stopWorkflow());
    }
    
    // Zoom controls
    const zoomInBtn = document.getElementById('zoom-in');
    if (zoomInBtn) {
      zoomInBtn.addEventListener('click', () => this.zoomIn());
    }
    
    const zoomOutBtn = document.getElementById('zoom-out');
    if (zoomOutBtn) {
      zoomOutBtn.addEventListener('click', () => this.zoomOut());
    }
    
    const fitBtn = document.getElementById('fit-to-screen');
    if (fitBtn) {
      fitBtn.addEventListener('click', () => this.fitToScreen());
    }
  }
  
  setupEventListeners() {
    // Canvas drop handling
    this.canvas.addEventListener('dragover', (e) => {
      e.preventDefault();
      e.dataTransfer.dropEffect = 'copy';
    });
    
    this.canvas.addEventListener('drop', (e) => {
      e.preventDefault();
      const nodeType = e.dataTransfer.getData('text/plain');
      if (nodeType) {
        const rect = this.canvas.getBoundingClientRect();
        const x = (e.clientX - rect.left - this.pan.x) / this.zoom;
        const y = (e.clientY - rect.top - this.pan.y) / this.zoom;
        this.addNode(nodeType, { x, y });
      }
    });
    
    // Canvas click handling
    this.svg.on('click', (event) => {
      if (event.target === this.svg.node() || event.target.classList.contains('grid-background')) {
        this.deselectAll();
      }
    });
    
    // WebSocket events for real-time updates
    if (window.app && window.app.ws) {
      window.app.ws.on('workflowStatus', (data) => {
        this.handleWorkflowStatus(data);
      });
      
      window.app.ws.on('nodeExecution', (data) => {
        this.handleNodeExecution(data);
      });
    }
  }
  
  setupKeyboardShortcuts() {
    document.addEventListener('keydown', (e) => {
      if (!this.canvas.contains(document.activeElement) && 
          document.activeElement.tagName !== 'INPUT' && 
          document.activeElement.tagName !== 'TEXTAREA') {
        return;
      }
      
      switch (e.key) {
        case 'Delete':
        case 'Backspace':
          if (this.selectedNode) {
            this.deleteNode(this.selectedNode.id);
          } else if (this.selectedConnection) {
            this.deleteConnection(this.selectedConnection.id);
          }
          break;
          
        case 'c':
          if (e.ctrlKey || e.metaKey) {
            e.preventDefault();
            this.copySelected();
          }
          break;
          
        case 'v':
          if (e.ctrlKey || e.metaKey) {
            e.preventDefault();
            this.paste();
          }
          break;
          
        case 'z':
          if (e.ctrlKey || e.metaKey) {
            e.preventDefault();
            if (e.shiftKey) {
              this.redo();
            } else {
              this.undo();
            }
          }
          break;
          
        case 'a':
          if (e.ctrlKey || e.metaKey) {
            e.preventDefault();
            this.selectAll();
          }
          break;
      }
    });
  }
  
  loadNodeTypes() {
    // Load available node types from server or config
    this.nodeTypes = {
      'llm-agent': {
        name: 'LLM Agent',
        category: 'AI Agents',
        icon: 'fas fa-brain',
        color: '#4CAF50',
        inputs: ['input'],
        outputs: ['output'],
        properties: {
          model: { type: 'select', options: ['gpt-4', 'gpt-3.5-turbo', 'claude-3'], default: 'gpt-4' },
          prompt: { type: 'textarea', default: '' },
          temperature: { type: 'number', min: 0, max: 2, step: 0.1, default: 0.7 },
          maxTokens: { type: 'number', min: 1, max: 4000, default: 1000 }
        }
      },
      'code-agent': {
        name: 'Code Agent',
        category: 'AI Agents',
        icon: 'fas fa-code',
        color: '#2196F3',
        inputs: ['input'],
        outputs: ['output', 'error'],
        properties: {
          language: { type: 'select', options: ['python', 'javascript', 'bash'], default: 'python' },
          code: { type: 'textarea', default: '' },
          timeout: { type: 'number', min: 1, max: 300, default: 30 }
        }
      },
      'data-source': {
        name: 'Data Source',
        category: 'Data Sources',
        icon: 'fas fa-database',
        color: '#FF9800',
        inputs: [],
        outputs: ['data'],
        properties: {
          type: { type: 'select', options: ['database', 'api', 'file'], default: 'database' },
          connection: { type: 'text', default: '' },
          query: { type: 'textarea', default: '' }
        }
      },
      'transform': {
        name: 'Transform',
        category: 'Processing',
        icon: 'fas fa-exchange-alt',
        color: '#9C27B0',
        inputs: ['input'],
        outputs: ['output'],
        properties: {
          operation: { type: 'select', options: ['map', 'filter', 'reduce'], default: 'map' },
          expression: { type: 'textarea', default: '' }
        }
      },
      'output': {
        name: 'Output',
        category: 'Outputs',
        icon: 'fas fa-arrow-right',
        color: '#607D8B',
        inputs: ['input'],
        outputs: [],
        properties: {
          type: { type: 'select', options: ['email', 'webhook', 'file'], default: 'email' },
          destination: { type: 'text', default: '' }
        }
      }
    };
    
    this.populatePalette();
  }
  
  populatePalette() {
    const palette = document.getElementById(this.options.paletteId);
    if (!palette) return;
    
    // Group nodes by category
    const categories = {};
    Object.entries(this.nodeTypes).forEach(([type, config]) => {
      if (!categories[config.category]) {
        categories[config.category] = [];
      }
      categories[config.category].push({ type, config });
    });
    
    // Clear existing content
    palette.innerHTML = '';
    
    // Create category sections
    Object.entries(categories).forEach(([category, nodes]) => {
      const categoryDiv = document.createElement('div');
      categoryDiv.className = 'palette-category';
      
      const header = document.createElement('div');
      header.className = 'palette-category-header';
      header.textContent = category;
      categoryDiv.appendChild(header);
      
      const content = document.createElement('div');
      content.className = 'palette-category-content';
      
      nodes.forEach(({ type, config }) => {
        const nodeDiv = document.createElement('div');
        nodeDiv.className = 'palette-node';
        nodeDiv.draggable = true;
        nodeDiv.dataset.nodeType = type;
        nodeDiv.style.borderLeftColor = config.color;
        
        nodeDiv.innerHTML = `
          <i class="${config.icon}"></i>
          <span>${config.name}</span>
        `;
        
        content.appendChild(nodeDiv);
      });
      
      categoryDiv.appendChild(content);
      palette.appendChild(categoryDiv);
    });
  }
  
  addNode(type, position = { x: 100, y: 100 }) {
    const nodeConfig = this.nodeTypes[type];
    if (!nodeConfig) {
      console.error('Unknown node type:', type);
      return null;
    }
    
    const id = this.generateId('node');
    const node = {
      id,
      type,
      name: nodeConfig.name,
      position: this.snapToGrid ? this.snapPosition(position) : position,
      properties: this.getDefaultProperties(nodeConfig),
      inputs: nodeConfig.inputs.map(input => ({ name: input, connected: false })),
      outputs: nodeConfig.outputs.map(output => ({ name: output, connections: [] })),
      status: 'idle'
    };
    
    this.nodes.set(id, node);
    this.renderNode(node);
    this.selectNode(id);
    this.saveState();
    
    return node;
  }
  
  renderNode(node) {
    const nodeConfig = this.nodeTypes[node.type];
    const nodeGroup = this.nodesGroup.append('g')
      .attr('class', `node node-${node.type}`)
      .attr('data-node-id', node.id)
      .attr('transform', `translate(${node.position.x}, ${node.position.y})`);
    
    // Node background
    const nodeRect = nodeGroup.append('rect')
      .attr('class', 'node-background')
      .attr('width', 200)
      .attr('height', 80)
      .attr('rx', 8)
      .attr('fill', 'var(--node-bg, #fff)')
      .attr('stroke', nodeConfig.color)
      .attr('stroke-width', 2);
    
    // Node header
    const headerGroup = nodeGroup.append('g')
      .attr('class', 'node-header');
    
    headerGroup.append('rect')
      .attr('width', 200)
      .attr('height', 30)
      .attr('rx', 6)
      .attr('fill', nodeConfig.color);
    
    headerGroup.append('text')
      .attr('x', 10)
      .attr('y', 20)
      .attr('fill', 'white')
      .attr('font-size', '12px')
      .attr('font-weight', 'bold')
      .text(node.name);
    
    // Node icon
    headerGroup.append('foreignObject')
      .attr('x', 170)
      .attr('y', 8)
      .attr('width', 20)
      .attr('height', 20)
      .append('xhtml:i')
      .attr('class', nodeConfig.icon)
      .style('color', 'white')
      .style('font-size', '14px');
    
    // Status indicator
    nodeGroup.append('circle')
      .attr('class', 'node-status')
      .attr('cx', 190)
      .attr('cy', 70)
      .attr('r', 4)
      .attr('fill', this.getStatusColor(node.status));
    
    // Input ports
    node.inputs.forEach((input, index) => {
      const portGroup = nodeGroup.append('g')
        .attr('class', 'input-port')
        .attr('data-port-name', input.name);
      
      portGroup.append('circle')
        .attr('cx', 0)
        .attr('cy', 45 + index * 15)
        .attr('r', 6)
        .attr('fill', 'var(--port-color, #666)')
        .attr('stroke', 'var(--port-border, #333)')
        .attr('stroke-width', 2);
      
      portGroup.append('text')
        .attr('x', 12)
        .attr('y', 49 + index * 15)
        .attr('font-size', '10px')
        .attr('fill', 'var(--text-color, #333)')
        .text(input.name);
    });
    
    // Output ports
    node.outputs.forEach((output, index) => {
      const portGroup = nodeGroup.append('g')
        .attr('class', 'output-port')
        .attr('data-port-name', output.name);
      
      portGroup.append('circle')
        .attr('cx', 200)
        .attr('cy', 45 + index * 15)
        .attr('r', 6)
        .attr('fill', 'var(--port-color, #666)')
        .attr('stroke', 'var(--port-border, #333)')
        .attr('stroke-width', 2);
      
      portGroup.append('text')
        .attr('x', 188)
        .attr('y', 49 + index * 15)
        .attr('font-size', '10px')
        .attr('fill', 'var(--text-color, #333)')
        .attr('text-anchor', 'end')
        .text(output.name);
    });
    
    // Setup node interactions
    this.setupNodeInteractions(nodeGroup, node);
  }
  
  setupNodeInteractions(nodeGroup, node) {
    // Node selection
    nodeGroup.on('click', (event) => {
      event.stopPropagation();
      this.selectNode(node.id);
    });
    
    // Node dragging
    const drag = d3.drag()
      .on('start', (event) => {
        this.draggedNode = node;
        nodeGroup.raise();
      })
      .on('drag', (event) => {
        const newPos = {
          x: node.position.x + event.dx,
          y: node.position.y + event.dy
        };
        
        if (this.snapToGrid) {
          newPos = this.snapPosition(newPos);
        }
        
        node.position = newPos;
        nodeGroup.attr('transform', `translate(${newPos.x}, ${newPos.y})`);
        this.updateConnections(node.id);
      })
      .on('end', () => {
        this.draggedNode = null;
        this.saveState();
      });
    
    nodeGroup.call(drag);
    
    // Port interactions
    nodeGroup.selectAll('.output-port circle')
      .on('mousedown', (event, d) => {
        event.stopPropagation();
        const portName = event.target.parentNode.dataset.portName;
        this.startConnection(node.id, portName, event);
      });
    
    nodeGroup.selectAll('.input-port circle')
      .on('mouseup', (event, d) => {
        if (this.connectionStart) {
          const portName = event.target.parentNode.dataset.portName;
          this.endConnection(node.id, portName);
        }
      });
  }
  
  selectNode(nodeId) {
    // Deselect previous
    this.deselectAll();
    
    const node = this.nodes.get(nodeId);
    if (!node) return;
    
    this.selectedNode = node;
    
    // Update visual selection
    this.nodesGroup.selectAll('.node')
      .classed('selected', false);
    
    this.nodesGroup.select(`[data-node-id="${nodeId}"]`)
      .classed('selected', true);
    
    // Update properties panel
    this.updatePropertiesPanel(node);
  }
  
  updatePropertiesPanel(node) {
    if (!this.propertiesPanel) return;
    
    const nodeConfig = this.nodeTypes[node.type];
    const content = this.propertiesPanel.querySelector('.properties-content');
    if (!content) return;
    
    content.innerHTML = `
      <div class="property-group">
        <h6>Basic Properties</h6>
        <div class="form-group">
          <label>Name</label>
          <input type="text" name="name" value="${node.name}" class="form-control">
        </div>
        <div class="form-group">
          <label>Type</label>
          <input type="text" value="${nodeConfig.name}" class="form-control" readonly>
        </div>
      </div>
      
      <div class="property-group">
        <h6>Node Properties</h6>
        ${this.renderNodeProperties(node, nodeConfig)}
      </div>
      
      <div class="property-group">
        <h6>Advanced</h6>
        <div class="form-group">
          <label>Timeout (seconds)</label>
          <input type="number" name="timeout" value="${node.properties.timeout || 30}" class="form-control">
        </div>
        <div class="form-check">
          <input type="checkbox" name="enabled" ${node.properties.enabled !== false ? 'checked' : ''} class="form-check-input">
          <label class="form-check-label">Enabled</label>
        </div>
      </div>
    `;
  }
  
  renderNodeProperties(node, nodeConfig) {
    if (!nodeConfig.properties) return '';
    
    return Object.entries(nodeConfig.properties).map(([key, config]) => {
      const value = node.properties[key] || config.default || '';
      
      switch (config.type) {
        case 'text':
          return `
            <div class="form-group">
              <label>${this.formatLabel(key)}</label>
              <input type="text" name="${key}" value="${value}" class="form-control">
            </div>
          `;
          
        case 'textarea':
          return `
            <div class="form-group">
              <label>${this.formatLabel(key)}</label>
              <textarea name="${key}" class="form-control" rows="3">${value}</textarea>
            </div>
          `;
          
        case 'number':
          return `
            <div class="form-group">
              <label>${this.formatLabel(key)}</label>
              <input type="number" name="${key}" value="${value}" 
                     min="${config.min || ''}" max="${config.max || ''}" 
                     step="${config.step || ''}" class="form-control">
            </div>
          `;
          
        case 'select':
          const options = config.options.map(opt => 
            `<option value="${opt}" ${opt === value ? 'selected' : ''}>${opt}</option>`
          ).join('');
          return `
            <div class="form-group">
              <label>${this.formatLabel(key)}</label>
              <select name="${key}" class="form-control">
                ${options}
              </select>
            </div>
          `;
          
        case 'checkbox':
          return `
            <div class="form-check">
              <input type="checkbox" name="${key}" ${value ? 'checked' : ''} class="form-check-input">
              <label class="form-check-label">${this.formatLabel(key)}</label>
            </div>
          `;
          
        default:
          return '';
      }
    }).join('');
  }
  
  formatLabel(key) {
    return key.charAt(0).toUpperCase() + key.slice(1).replace(/([A-Z])/g, ' $1');
  }
  
  updateNodeProperty(nodeId, property, value) {
    const node = this.nodes.get(nodeId);
    if (!node) return;
    
    if (property === 'name') {
      node.name = value;
      // Update visual representation
      this.nodesGroup.select(`[data-node-id="${nodeId}"] .node-header text`)
        .text(value);
    } else {
      node.properties[property] = value;
    }
    
    this.saveState();
  }
  
  startConnection(nodeId, portName, event) {
    this.connectionStart = {
      nodeId,
      portName,
      startPos: {
        x: event.pageX,
        y: event.pageY
      }
    };
    
    // Create temporary connection line
    this.tempConnection = this.connectionsGroup.append('line')
      .attr('class', 'temp-connection')
      .attr('stroke', 'var(--connection-color, #666)')
      .attr('stroke-width', 2)
      .attr('stroke-dasharray', '5,5');
    
    // Setup mouse move handler
    const mouseMoveHandler = (e) => {
      if (this.tempConnection) {
        const rect = this.canvas.getBoundingClientRect();
        const endX = (e.clientX - rect.left - this.pan.x) / this.zoom;
        const endY = (e.clientY - rect.top - this.pan.y) / this.zoom;
        
        const startNode = this.nodes.get(this.connectionStart.nodeId);
        const startX = startNode.position.x + 200;
        const startY = startNode.position.y + 45;
        
        this.tempConnection
          .attr('x1', startX)
          .attr('y1', startY)
          .attr('x2', endX)
          .attr('y2', endY);
      }
    };
    
    const mouseUpHandler = () => {
      this.cancelConnection();
      document.removeEventListener('mousemove', mouseMoveHandler);
      document.removeEventListener('mouseup', mouseUpHandler);
    };
    
    document.addEventListener('mousemove', mouseMoveHandler);
    document.addEventListener('mouseup', mouseUpHandler);
  }
  
  endConnection(targetNodeId, targetPortName) {
    if (!this.connectionStart) return;
    
    const sourceNodeId = this.connectionStart.nodeId;
    const sourcePortName = this.connectionStart.portName;
    
    // Validate connection
    if (sourceNodeId === targetNodeId) {
      this.cancelConnection();
      return;
    }
    
    // Check if connection already exists
    const existingConnection = Array.from(this.connections.values())
      .find(conn => 
        conn.source.nodeId === sourceNodeId && 
        conn.source.portName === sourcePortName &&
        conn.target.nodeId === targetNodeId && 
        conn.target.portName === targetPortName
      );
    
    if (existingConnection) {
      this.cancelConnection();
      return;
    }
    
    // Create connection
    const connectionId = this.generateId('connection');
    const connection = {
      id: connectionId,
      source: { nodeId: sourceNodeId, portName: sourcePortName },
      target: { nodeId: targetNodeId, portName: targetPortName }
    };
    
    this.connections.set(connectionId, connection);
    this.renderConnection(connection);
    this.updateNodeConnections();
    this.cancelConnection();
    this.saveState();
  }
  
  cancelConnection() {
    if (this.tempConnection) {
      this.tempConnection.remove();
      this.tempConnection = null;
    }
    this.connectionStart = null;
  }
  
  renderConnection(connection) {
    const sourceNode = this.nodes.get(connection.source.nodeId);
    const targetNode = this.nodes.get(connection.target.nodeId);
    
    if (!sourceNode || !targetNode) return;
    
    const startX = sourceNode.position.x + 200;
    const startY = sourceNode.position.y + 45;
    const endX = targetNode.position.x;
    const endY = targetNode.position.y + 45;
    
    const connectionGroup = this.connectionsGroup.append('g')
      .attr('class', 'connection')
      .attr('data-connection-id', connection.id);
    
    // Create curved path
    const midX = (startX + endX) / 2;
    const path = `M ${startX} ${startY} C ${midX} ${startY} ${midX} ${endY} ${endX} ${endY}`;
    
    connectionGroup.append('path')
      .attr('d', path)
      .attr('fill', 'none')
      .attr('stroke', 'var(--connection-color, #666)')
      .attr('stroke-width', 2)
      .attr('marker-end', 'url(#arrowhead)');
    
    // Setup connection interactions
    connectionGroup.on('click', (event) => {
      event.stopPropagation();
      this.selectConnection(connection.id);
    });
  }
  
  updateConnections(nodeId) {
    // Update all connections involving this node
    this.connections.forEach((connection, id) => {
      if (connection.source.nodeId === nodeId || connection.target.nodeId === nodeId) {
        // Remove old visual representation
        this.connectionsGroup.select(`[data-connection-id="${id}"]`).remove();
        // Re-render
        this.renderConnection(connection);
      }
    });
  }
  
  // Additional methods for workflow management, execution, etc.
  // ... (continuing with remaining methods)
  
  generateId(prefix = 'item') {
    return `${prefix}-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
  }
  
  snapPosition(position) {
    return {
      x: Math.round(position.x / this.options.gridSize) * this.options.gridSize,
      y: Math.round(position.y / this.options.gridSize) * this.options.gridSize
    };
  }
  
  getDefaultProperties(nodeConfig) {
    const properties = {};
    if (nodeConfig.properties) {
      Object.entries(nodeConfig.properties).forEach(([key, config]) => {
        properties[key] = config.default;
      });
    }
    return properties;
  }
  
  getStatusColor(status) {
    const colors = {
      idle: '#6c757d',
      running: '#007bff',
      success: '#28a745',
      error: '#dc3545',
      warning: '#ffc107'
    };
    return colors[status] || colors.idle;
  }
  
  deselectAll() {
    this.selectedNode = null;
    this.selectedConnection = null;
    
    this.nodesGroup.selectAll('.node').classed('selected', false);
    this.connectionsGroup.selectAll('.connection').classed('selected', false);
    
    if (this.propertiesPanel) {
      const content = this.propertiesPanel.querySelector('.properties-content');
      if (content) {
        content.innerHTML = '<p class="text-muted">Select a node to edit properties</p>';
      }
    }
  }
  
  saveState() {
    const state = {
      nodes: Array.from(this.nodes.values()),
      connections: Array.from(this.connections.values()),
      timestamp: Date.now()
    };
    
    this.history = this.history.slice(0, this.historyIndex + 1);
    this.history.push(state);
    this.historyIndex = this.history.length - 1;
    
    // Limit history size
    if (this.history.length > 50) {
      this.history = this.history.slice(-50);
      this.historyIndex = this.history.length - 1;
    }
  }
  
  // Export workflow data
  exportWorkflow() {
    return {
      id: this.workflow?.id || null,
      name: this.workflow?.name || 'Untitled Workflow',
      description: this.workflow?.description || '',
      nodes: Array.from(this.nodes.values()),
      connections: Array.from(this.connections.values()),
      metadata: {
        created: this.workflow?.created || Date.now(),
        modified: Date.now(),
        version: '1.0'
      }
    };
  }
}

// ===== WORKFLOW EXECUTION =====

class WorkflowExecutor {
  constructor(builder) {
    this.builder = builder;
    this.executionLog = [];
    this.isRunning = false;
  }
  
  async runWorkflow() {
    if (this.isRunning) {
      console.warn('Workflow is already running');
      return;
    }
    
    this.isRunning = true;
    this.executionLog = [];
    
    try {
      const workflowData = this.builder.exportWorkflow();
      
      // Send to backend for execution
      const response = await window.app.api.post('/workflows/execute', workflowData);
      
      if (response.success) {
        this.logMessage('Workflow execution started', 'info');
        this.builder.isExecuting = true;
        this.updateToolbarState();
      } else {
        throw new Error(response.error || 'Failed to start workflow');
      }
    } catch (error) {
      console.error('Error running workflow:', error);
      this.logMessage(`Error: ${error.message}`, 'error');
      this.isRunning = false;
    }
  }
  
  stopWorkflow() {
    if (!this.isRunning) return;
    
    // Send stop signal to backend
    window.app.api.post('/workflows/stop')
      .then(() => {
        this.logMessage('Workflow stopped', 'warning');
        this.isRunning = false;
        this.builder.isExecuting = false;
        this.updateToolbarState();
      })
      .catch(error => {
        console.error('Error stopping workflow:', error);
      });
  }
  
  logMessage(message, type = 'info') {
    const logEntry = {
      timestamp: Date.now(),
      message,
      type
    };
    
    this.executionLog.push(logEntry);
    this.updateExecutionLog();
  }
  
  updateExecutionLog() {
    const logContainer = document.getElementById('execution-log');
    if (!logContainer) return;
    
    const logHtml = this.executionLog.map(entry => {
      const time = new Date(entry.timestamp).toLocaleTimeString();
      return `
        <div class="log-entry log-${entry.type}">
          <span class="log-time">${time}</span>
          <span class="log-message">${entry.message}</span>
        </div>
      `;
    }).join('');
    
    logContainer.innerHTML = logHtml;
    logContainer.scrollTop = logContainer.scrollHeight;
  }
  
  updateToolbarState() {
    const runBtn = document.getElementById('workflow-run');
    const stopBtn = document.getElementById('workflow-stop');
    
    if (runBtn) {
      runBtn.disabled = this.isRunning;
    }
    
    if (stopBtn) {
      stopBtn.disabled = !this.isRunning;
    }
  }
}

// ===== INITIALIZATION =====

let workflowBuilder;
let workflowExecutor;

function initializeWorkflowBuilder() {
  // Only initialize if we're on the workflow builder page
  if (!document.getElementById('workflow-canvas')) {
    return;
  }
  
  workflowBuilder = new WorkflowBuilder();
  workflowExecutor = new WorkflowExecutor(workflowBuilder);
  
  // Make globally available
  window.workflowBuilder = workflowBuilder;
  window.workflowExecutor = workflowExecutor;
  
  // Add to SnashApp if available
  if (window.SnashApp) {
    window.SnashApp.modules.workflowBuilder = workflowBuilder;
    window.SnashApp.modules.workflowExecutor = workflowExecutor;
  }
  
  console.log('Workflow Builder module initialized');
}

// Initialize when DOM is ready
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initializeWorkflowBuilder);
} else {
  initializeWorkflowBuilder();
}

// ===== EXPORTS =====

if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    WorkflowBuilder,
    WorkflowExecutor
  };
}

console.log('Connect by Snash - Workflow Builder Module Loaded');