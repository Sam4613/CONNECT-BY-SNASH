/**
 * Connect by Snash - Workflow Builder
 * Advanced visual workflow builder with drag-and-drop functionality
 */

// ===== WORKFLOW BUILDER CLASS =====
class WorkflowBuilder {
    constructor(canvasId, options = {}) {
        this.canvas = document.getElementById(canvasId);
        this.options = {
            gridSize: 20,
            snapToGrid: true,
            autoSave: true,
            autoSaveInterval: 30000,
            maxZoom: 3,
            minZoom: 0.3,
            ...options
        };
        
        this.nodes = new Map();
        this.connections = new Map();
        this.selectedNodes = new Set();
        this.selectedConnections = new Set();
        
        this.isDragging = false;
        this.isConnecting = false;
        this.dragOffset = { x: 0, y: 0 };
        this.connectionStart = null;
        this.tempConnection = null;
        
        this.zoom = 1;
        this.panOffset = { x: 0, y: 0 };
        this.isPanning = false;
        
        this.history = [];
        this.historyIndex = -1;
        this.maxHistorySize = 50;
        
        this.init();
    }
    
    init() {
        this.setupCanvas();
        this.setupEventListeners();
        this.setupNodePalette();
        this.setupToolbar();
        this.setupPropertiesPanel();
        
        if (this.options.autoSave) {
            this.setupAutoSave();
        }
        
        this.render();
    }
    
    setupCanvas() {
        this.canvas.style.position = 'relative';
        this.canvas.style.overflow = 'hidden';
        this.canvas.style.cursor = 'default';
        
        // Create SVG for connections
        this.svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        this.svg.style.position = 'absolute';
        this.svg.style.top = '0';
        this.svg.style.left = '0';
        this.svg.style.width = '100%';
        this.svg.style.height = '100%';
        this.svg.style.pointerEvents = 'none';
        this.svg.style.zIndex = '1';
        this.canvas.appendChild(this.svg);
        
        // Create nodes container
        this.nodesContainer = document.createElement('div');
        this.nodesContainer.style.position = 'absolute';
        this.nodesContainer.style.top = '0';
        this.nodesContainer.style.left = '0';
        this.nodesContainer.style.width = '100%';
        this.nodesContainer.style.height = '100%';
        this.nodesContainer.style.zIndex = '2';
        this.canvas.appendChild(this.nodesContainer);
        
        this.drawGrid();
    }
    
    setupEventListeners() {
        // Mouse events
        this.canvas.addEventListener('mousedown', this.handleMouseDown.bind(this));
        this.canvas.addEventListener('mousemove', this.handleMouseMove.bind(this));
        this.canvas.addEventListener('mouseup', this.handleMouseUp.bind(this));
        this.canvas.addEventListener('wheel', this.handleWheel.bind(this));
        
        // Keyboard events
        document.addEventListener('keydown', this.handleKeyDown.bind(this));
        document.addEventListener('keyup', this.handleKeyUp.bind(this));
        
        // Context menu
        this.canvas.addEventListener('contextmenu', this.handleContextMenu.bind(this));
        
        // Drag and drop from palette
        this.canvas.addEventListener('dragover', this.handleDragOver.bind(this));
        this.canvas.addEventListener('drop', this.handleDrop.bind(this));
        
        // Window events
        window.addEventListener('resize', this.handleResize.bind(this));
    }
    
    setupNodePalette() {
        const palette = document.getElementById('node-palette');
        if (!palette) return;
        
        const nodeTypes = [
            {
                type: 'trigger',
                name: 'HTTP Trigger',
                icon: 'fas fa-globe',
                category: 'triggers',
                description: 'Triggers workflow on HTTP request'
            },
            {
                type: 'trigger',
                name: 'Schedule Trigger',
                icon: 'fas fa-clock',
                category: 'triggers',
                description: 'Triggers workflow on schedule'
            },
            {
                type: 'ai-agent',
                name: 'LLM Agent',
                icon: 'fas fa-robot',
                category: 'ai',
                description: 'AI language model agent'
            },
            {
                type: 'ai-agent',
                name: 'Vision Agent',
                icon: 'fas fa-eye',
                category: 'ai',
                description: 'AI vision analysis agent'
            },
            {
                type: 'processing',
                name: 'Data Transform',
                icon: 'fas fa-exchange-alt',
                category: 'processing',
                description: 'Transform and process data'
            },
            {
                type: 'processing',
                name: 'Condition',
                icon: 'fas fa-code-branch',
                category: 'processing',
                description: 'Conditional logic branching'
            },
            {
                type: 'integration',
                name: 'Database',
                icon: 'fas fa-database',
                category: 'integrations',
                description: 'Database operations'
            },
            {
                type: 'integration',
                name: 'API Call',
                icon: 'fas fa-plug',
                category: 'integrations',
                description: 'External API integration'
            },
            {
                type: 'output',
                name: 'Email',
                icon: 'fas fa-envelope',
                category: 'outputs',
                description: 'Send email notification'
            },
            {
                type: 'output',
                name: 'Webhook',
                icon: 'fas fa-share',
                category: 'outputs',
                description: 'Send webhook notification'
            }
        ];
        
        // Group by category
        const categories = {};
        nodeTypes.forEach(node => {
            if (!categories[node.category]) {
                categories[node.category] = [];
            }
            categories[node.category].push(node);
        });
        
        // Render palette
        Object.keys(categories).forEach(category => {
            const categoryDiv = document.createElement('div');
            categoryDiv.className = 'node-category mb-3';
            
            const categoryTitle = document.createElement('h6');
            categoryTitle.className = 'text-muted text-uppercase fw-bold mb-2';
            categoryTitle.textContent = category;
            categoryDiv.appendChild(categoryTitle);
            
            categories[category].forEach(node => {
                const nodeElement = this.createPaletteNode(node);
                categoryDiv.appendChild(nodeElement);
            });
            
            palette.appendChild(categoryDiv);
        });
    }
    
    createPaletteNode(nodeConfig) {
        const nodeElement = document.createElement('div');
        nodeElement.className = 'palette-node';
        nodeElement.draggable = true;
        nodeElement.dataset.nodeType = nodeConfig.type;
        nodeElement.dataset.nodeName = nodeConfig.name;
        
        nodeElement.innerHTML = `
            <div class="d-flex align-items-center p-2 border rounded mb-2 bg-white shadow-sm" style="cursor: grab;">
                <i class="${nodeConfig.icon} me-2 text-primary"></i>
                <div class="flex-grow-1">
                    <div class="fw-medium">${nodeConfig.name}</div>
                    <small class="text-muted">${nodeConfig.description}</small>
                </div>
            </div>
        `;
        
        nodeElement.addEventListener('dragstart', (e) => {
            e.dataTransfer.setData('application/json', JSON.stringify(nodeConfig));
            e.dataTransfer.effectAllowed = 'copy';
        });
        
        return nodeElement;
    }
    
    setupToolbar() {
        // Save button
        const saveBtn = document.getElementById('save-workflow');
        if (saveBtn) {
            saveBtn.addEventListener('click', () => this.saveWorkflow());
        }
        
        // Validate button
        const validateBtn = document.getElementById('validate-workflow');
        if (validateBtn) {
            validateBtn.addEventListener('click', () => this.validateWorkflow());
        }
        
        // Test button
        const testBtn = document.getElementById('test-workflow');
        if (testBtn) {
            testBtn.addEventListener('click', () => this.testWorkflow());
        }
        
        // Zoom controls
        const zoomInBtn = document.getElementById('zoom-in');
        const zoomOutBtn = document.getElementById('zoom-out');
        const zoomResetBtn = document.getElementById('zoom-reset');
        
        if (zoomInBtn) zoomInBtn.addEventListener('click', () => this.zoomIn());
        if (zoomOutBtn) zoomOutBtn.addEventListener('click', () => this.zoomOut());
        if (zoomResetBtn) zoomResetBtn.addEventListener('click', () => this.resetZoom());
        
        // Undo/Redo
        const undoBtn = document.getElementById('undo');
        const redoBtn = document.getElementById('redo');
        
        if (undoBtn) undoBtn.addEventListener('click', () => this.undo());
        if (redoBtn) redoBtn.addEventListener('click', () => this.redo());
    }
    
    setupPropertiesPanel() {
        this.propertiesPanel = document.getElementById('properties-panel');
        if (!this.propertiesPanel) return;
        
        // Default workflow properties
        this.showWorkflowProperties();
    }
    
    setupAutoSave() {
        setInterval(() => {
            this.autoSave();
        }, this.options.autoSaveInterval);
    }
    
    // ===== NODE MANAGEMENT =====
    
    createNode(type, name, x, y, config = {}) {
        const nodeId = this.generateId();
        const node = {
            id: nodeId,
            type,
            name,
            x,
            y,
            width: 200,
            height: 80,
            inputs: this.getNodeInputs(type),
            outputs: this.getNodeOutputs(type),
            config: { ...this.getDefaultNodeConfig(type), ...config },
            element: null
        };
        
        node.element = this.createNodeElement(node);
        this.nodes.set(nodeId, node);
        this.nodesContainer.appendChild(node.element);
        
        this.saveState();
        return node;
    }
    
    createNodeElement(node) {
        const element = document.createElement('div');
        element.className = 'workflow-node';
        element.dataset.nodeId = node.id;
        element.style.position = 'absolute';
        element.style.left = node.x + 'px';
        element.style.top = node.y + 'px';
        element.style.width = node.width + 'px';
        element.style.minHeight = node.height + 'px';
        element.style.zIndex = '10';
        
        const nodeClass = this.getNodeClass(node.type);
        element.innerHTML = `
            <div class="card ${nodeClass} h-100">
                <div class="card-header d-flex align-items-center p-2">
                    <i class="${this.getNodeIcon(node.type)} me-2"></i>
                    <span class="fw-medium flex-grow-1">${node.name}</span>
                    <div class="node-controls">
                        <button class="btn btn-sm btn-outline-secondary" data-action="edit">
                            <i class="fas fa-cog"></i>
                        </button>
                        <button class="btn btn-sm btn-outline-danger" data-action="delete">
                            <i class="fas fa-trash"></i>
                        </button>
                    </div>
                </div>
                <div class="card-body p-2">
                    <div class="node-status mb-2">
                        <span class="badge bg-secondary">Ready</span>
                    </div>
                    <div class="node-description text-muted small">
                        ${this.getNodeDescription(node.type)}
                    </div>
                </div>
                ${this.createNodePorts(node)}
            </div>
        `;
        
        this.setupNodeEventListeners(element, node);
        return element;
    }
    
    createNodePorts(node) {
        let portsHtml = '';
        
        // Input ports
        if (node.inputs.length > 0) {
            portsHtml += '<div class="node-inputs">';
            node.inputs.forEach((input, index) => {
                portsHtml += `
                    <div class="node-port input-port" data-port-type="input" data-port-index="${index}" title="${input.name}">
                        <div class="port-dot"></div>
                    </div>
                `;
            });
            portsHtml += '</div>';
        }
        
        // Output ports
        if (node.outputs.length > 0) {
            portsHtml += '<div class="node-outputs">';
            node.outputs.forEach((output, index) => {
                portsHtml += `
                    <div class="node-port output-port" data-port-type="output" data-port-index="${index}" title="${output.name}">
                        <div class="port-dot"></div>
                    </div>
                `;
            });
            portsHtml += '</div>';
        }
        
        return portsHtml;
    }
    
    setupNodeEventListeners(element, node) {
        // Node selection
        element.addEventListener('mousedown', (e) => {
            if (e.target.closest('.node-controls')) return;
            
            e.stopPropagation();
            
            if (!e.ctrlKey && !e.metaKey) {
                this.clearSelection();
            }
            
            this.selectNode(node.id);
            this.showNodeProperties(node);
            
            // Start dragging
            this.isDragging = true;
            this.dragOffset = {
                x: e.clientX - node.x,
                y: e.clientY - node.y
            };
        });
        
        // Node controls
        element.addEventListener('click', (e) => {
            const action = e.target.closest('[data-action]')?.dataset.action;
            if (action === 'edit') {
                this.editNode(node);
            } else if (action === 'delete') {
                this.deleteNode(node.id);
            }
        });
        
        // Port connections
        const ports = element.querySelectorAll('.node-port');
        ports.forEach(port => {
            port.addEventListener('mousedown', (e) => {
                e.stopPropagation();
                this.startConnection(node.id, port);
            });
        });
    }
    
    // ===== CONNECTION MANAGEMENT =====
    
    createConnection(fromNodeId, fromPort, toNodeId, toPort) {
        const connectionId = this.generateId();
        const connection = {
            id: connectionId,
            from: { nodeId: fromNodeId, port: fromPort },
            to: { nodeId: toNodeId, port: toPort },
            element: null
        };
        
        connection.element = this.createConnectionElement(connection);
        this.connections.set(connectionId, connection);
        
        this.saveState();
        return connection;
    }
    
    createConnectionElement(connection) {
        const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
        path.setAttribute('class', 'connection-path');
        path.setAttribute('stroke', '#6c757d');
        path.setAttribute('stroke-width', '2');
        path.setAttribute('fill', 'none');
        path.dataset.connectionId = connection.id;
        
        this.svg.appendChild(path);
        this.updateConnectionPath(connection);
        
        return path;
    }
    
    updateConnectionPath(connection) {
        const fromNode = this.nodes.get(connection.from.nodeId);
        const toNode = this.nodes.get(connection.to.nodeId);
        
        if (!fromNode || !toNode) return;
        
        const fromPos = this.getPortPosition(fromNode, connection.from.port, 'output');
        const toPos = this.getPortPosition(toNode, connection.to.port, 'input');
        
        const path = this.createBezierPath(fromPos, toPos);
        connection.element.setAttribute('d', path);
    }
    
    createBezierPath(from, to) {
        const dx = to.x - from.x;
        const dy = to.y - from.y;
        
        const cp1x = from.x + Math.max(50, Math.abs(dx) * 0.5);
        const cp1y = from.y;
        const cp2x = to.x - Math.max(50, Math.abs(dx) * 0.5);
        const cp2y = to.y;
        
        return `M ${from.x} ${from.y} C ${cp1x} ${cp1y}, ${cp2x} ${cp2y}, ${to.x} ${to.y}`;
    }
    
    getPortPosition(node, portIndex, portType) {
        const element = node.element;
        const rect = element.getBoundingClientRect();
        const canvasRect = this.canvas.getBoundingClientRect();
        
        const x = rect.left - canvasRect.left + (portType === 'output' ? rect.width : 0);
        const y = rect.top - canvasRect.top + rect.height / 2;
        
        return { x, y };
    }
    
    // ===== EVENT HANDLERS =====
    
    handleMouseDown(e) {
        if (e.target === this.canvas || e.target === this.nodesContainer) {
            this.isPanning = true;
            this.panStart = { x: e.clientX, y: e.clientY };
            this.clearSelection();
            this.showWorkflowProperties();
        }
    }
    
    handleMouseMove(e) {
        if (this.isDragging && this.selectedNodes.size > 0) {
            const newX = e.clientX - this.dragOffset.x;
            const newY = e.clientY - this.dragOffset.y;
            
            this.selectedNodes.forEach(nodeId => {
                const node = this.nodes.get(nodeId);
                if (node) {
                    this.moveNode(node, newX, newY);
                }
            });
        } else if (this.isPanning) {
            const dx = e.clientX - this.panStart.x;
            const dy = e.clientY - this.panStart.y;
            
            this.panOffset.x += dx;
            this.panOffset.y += dy;
            
            this.updateTransform();
            
            this.panStart = { x: e.clientX, y: e.clientY };
        } else if (this.isConnecting && this.tempConnection) {
            this.updateTempConnection(e);
        }
    }
    
    handleMouseUp(e) {
        this.isDragging = false;
        this.isPanning = false;
        
        if (this.isConnecting) {
            this.finishConnection(e);
        }
    }
    
    handleWheel(e) {
        e.preventDefault();
        
        const delta = e.deltaY > 0 ? 0.9 : 1.1;
        const newZoom = Math.max(this.options.minZoom, Math.min(this.options.maxZoom, this.zoom * delta));
        
        if (newZoom !== this.zoom) {
            this.zoom = newZoom;
            this.updateTransform();
        }
    }
    
    handleKeyDown(e) {
        if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
        
        switch (e.key) {
            case 'Delete':
            case 'Backspace':
                this.deleteSelected();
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
            case 'Escape':
                this.clearSelection();
                this.cancelConnection();
                break;
        }
    }
    
    handleKeyUp(e) {
        // Handle key up events if needed
    }
    
    handleContextMenu(e) {
        e.preventDefault();
        // Show context menu
    }
    
    handleDragOver(e) {
        e.preventDefault();
        e.dataTransfer.dropEffect = 'copy';
    }
    
    handleDrop(e) {
        e.preventDefault();
        
        try {
            const nodeConfig = JSON.parse(e.dataTransfer.getData('application/json'));
            const rect = this.canvas.getBoundingClientRect();
            const x = e.clientX - rect.left - this.panOffset.x;
            const y = e.clientY - rect.top - this.panOffset.y;
            
            this.createNode(nodeConfig.type, nodeConfig.name, x, y);
        } catch (error) {
            console.error('Error creating node from drop:', error);
        }
    }
    
    handleResize() {
        this.render();
    }
    
    // ===== UTILITY METHODS =====
    
    generateId() {
        return 'node_' + Math.random().toString(36).substr(2, 9);
    }
    
    getNodeInputs(type) {
        const inputs = {
            'trigger': [],
            'ai-agent': [{ name: 'input', type: 'any' }],
            'processing': [{ name: 'input', type: 'any' }],
            'integration': [{ name: 'input', type: 'any' }],
            'output': [{ name: 'input', type: 'any' }]
        };
        return inputs[type] || [];
    }
    
    getNodeOutputs(type) {
        const outputs = {
            'trigger': [{ name: 'output', type: 'any' }],
            'ai-agent': [{ name: 'output', type: 'any' }],
            'processing': [{ name: 'output', type: 'any' }, { name: 'error', type: 'error' }],
            'integration': [{ name: 'output', type: 'any' }, { name: 'error', type: 'error' }],
            'output': []
        };
        return outputs[type] || [];
    }
    
    getDefaultNodeConfig(type) {
        const configs = {
            'trigger': { method: 'GET', path: '/webhook' },
            'ai-agent': { model: 'gpt-4', temperature: 0.7, maxTokens: 1000 },
            'processing': { operation: 'transform' },
            'integration': { service: 'database', operation: 'select' },
            'output': { format: 'json' }
        };
        return configs[type] || {};
    }
    
    getNodeClass(type) {
        const classes = {
            'trigger': 'border-success',
            'ai-agent': 'border-primary',
            'processing': 'border-warning',
            'integration': 'border-info',
            'output': 'border-danger'
        };
        return classes[type] || 'border-secondary';
    }
    
    getNodeIcon(type) {
        const icons = {
            'trigger': 'fas fa-play',
            'ai-agent': 'fas fa-robot',
            'processing': 'fas fa-cogs',
            'integration': 'fas fa-plug',
            'output': 'fas fa-paper-plane'
        };
        return icons[type] || 'fas fa-cube';
    }
    
    getNodeDescription(type) {
        const descriptions = {
            'trigger': 'Starts the workflow',
            'ai-agent': 'AI processing node',
            'processing': 'Data processing',
            'integration': 'External integration',
            'output': 'Output result'
        };
        return descriptions[type] || 'Workflow node';
    }
    
    // ===== WORKFLOW OPERATIONS =====
    
    saveWorkflow() {
        const workflow = this.exportWorkflow();
        
        if (window.api) {
            window.api.post('/workflows/save', workflow)
                .then(response => {
                    showToast('Workflow saved successfully', 'success');
                })
                .catch(error => {
                    console.error('Error saving workflow:', error);
                    showToast('Error saving workflow', 'error');
                });
        }
    }
    
    validateWorkflow() {
        const errors = [];
        
        // Check for trigger nodes
        const triggerNodes = Array.from(this.nodes.values()).filter(node => node.type === 'trigger');
        if (triggerNodes.length === 0) {
            errors.push('Workflow must have at least one trigger node');
        }
        
        // Check for disconnected nodes
        this.nodes.forEach(node => {
            if (node.type !== 'trigger' && !this.hasIncomingConnection(node.id)) {
                errors.push(`Node "${node.name}" is not connected`);
            }
        });
        
        // Check for circular dependencies
        if (this.hasCircularDependency()) {
            errors.push('Workflow contains circular dependencies');
        }
        
        if (errors.length === 0) {
            showToast('Workflow validation passed', 'success');
        } else {
            showToast(`Validation failed: ${errors.join(', ')}`, 'error');
        }
        
        return errors;
    }
    
    testWorkflow() {
        const errors = this.validateWorkflow();
        if (errors.length > 0) {
            return;
        }
        
        const workflow = this.exportWorkflow();
        
        if (window.api) {
            window.api.post('/workflows/test', workflow)
                .then(response => {
                    showToast('Workflow test completed', 'success');
                    console.log('Test result:', response);
                })
                .catch(error => {
                    console.error('Error testing workflow:', error);
                    showToast('Error testing workflow', 'error');
                });
        }
    }
    
    exportWorkflow() {
        const nodes = Array.from(this.nodes.values()).map(node => ({
            id: node.id,
            type: node.type,
            name: node.name,
            x: node.x,
            y: node.y,
            config: node.config
        }));
        
        const connections = Array.from(this.connections.values()).map(conn => ({
            id: conn.id,
            from: conn.from,
            to: conn.to
        }));
        
        return {
            nodes,
            connections,
            metadata: {
                version: '1.0',
                created: new Date().toISOString(),
                zoom: this.zoom,
                panOffset: this.panOffset
            }
        };
    }
    
    importWorkflow(workflowData) {
        this.clear();
        
        // Import nodes
        workflowData.nodes.forEach(nodeData => {
            const node = this.createNode(
                nodeData.type,
                nodeData.name,
                nodeData.x,
                nodeData.y,
                nodeData.config
            );
            node.id = nodeData.id;
            this.nodes.delete(node.id);
            this.nodes.set(nodeData.id, node);
        });
        
        // Import connections
        workflowData.connections.forEach(connData => {
            const connection = this.createConnection(
                connData.from.nodeId,
                connData.from.port,
                connData.to.nodeId,
                connData.to.port
            );
            connection.id = connData.id;
            this.connections.delete(connection.id);
            this.connections.set(connData.id, connection);
        });
        
        // Restore viewport
        if (workflowData.metadata) {
            this.zoom = workflowData.metadata.zoom || 1;
            this.panOffset = workflowData.metadata.panOffset || { x: 0, y: 0 };
            this.updateTransform();
        }
        
        this.render();
    }
    
    clear() {
        this.nodes.clear();
        this.connections.clear();
        this.selectedNodes.clear();
        this.selectedConnections.clear();
        this.nodesContainer.innerHTML = '';
        this.svg.innerHTML = '';
        this.history = [];
        this.historyIndex = -1;
    }
    
    // ===== RENDERING =====
    
    render() {
        this.updateAllConnections();
        this.drawGrid();
    }
    
    updateAllConnections() {
        this.connections.forEach(connection => {
            this.updateConnectionPath(connection);
        });
    }
    
    drawGrid() {
        // Implementation for grid drawing
        const canvas = this.canvas;
        const gridSize = this.options.gridSize * this.zoom;
        
        // Remove existing grid
        const existingGrid = canvas.querySelector('.grid-overlay');
        if (existingGrid) {
            existingGrid.remove();
        }
        
        // Create new grid
        const gridOverlay = document.createElement('div');
        gridOverlay.className = 'grid-overlay';
        gridOverlay.style.position = 'absolute';
        gridOverlay.style.top = '0';
        gridOverlay.style.left = '0';
        gridOverlay.style.width = '100%';
        gridOverlay.style.height = '100%';
        gridOverlay.style.pointerEvents = 'none';
        gridOverlay.style.opacity = '0.1';
        gridOverlay.style.backgroundImage = `
            linear-gradient(to right, #000 1px, transparent 1px),
            linear-gradient(to bottom, #000 1px, transparent 1px)
        `;
        gridOverlay.style.backgroundSize = `${gridSize}px ${gridSize}px`;
        
        canvas.insertBefore(gridOverlay, canvas.firstChild);
    }
    
    updateTransform() {
        const transform = `translate(${this.panOffset.x}px, ${this.panOffset.y}px) scale(${this.zoom})`;
        this.nodesContainer.style.transform = transform;
        this.svg.style.transform = transform;
    }
    
    // ===== SELECTION MANAGEMENT =====
    
    selectNode(nodeId) {
        this.selectedNodes.add(nodeId);
        const node = this.nodes.get(nodeId);
        if (node && node.element) {
            node.element.classList.add('selected');
        }
    }
    
    deselectNode(nodeId) {
        this.selectedNodes.delete(nodeId);
        const node = this.nodes.get(nodeId);
        if (node && node.element) {
            node.element.classList.remove('selected');
        }
    }
    
    clearSelection() {
        this.selectedNodes.forEach(nodeId => this.deselectNode(nodeId));
        this.selectedConnections.forEach(connId => this.deselectConnection(connId));
    }
    
    selectAll() {
        this.nodes.forEach((node, nodeId) => this.selectNode(nodeId));
    }
    
    // ===== HISTORY MANAGEMENT =====
    
    saveState() {
        const state = this.exportWorkflow();
        
        // Remove future history if we're not at the end
        if (this.historyIndex < this.history.length - 1) {
            this.history = this.history.slice(0, this.historyIndex + 1);
        }
        
        this.history.push(JSON.stringify(state));
        
        // Limit history size
        if (this.history.length > this.maxHistorySize) {
            this.history.shift();
        } else {
            this.historyIndex++;
        }
    }
    
    undo() {
        if (this.historyIndex > 0) {
            this.historyIndex--;
            const state = JSON.parse(this.history[this.historyIndex]);
            this.importWorkflow(state);
        }
    }
    
    redo() {
        if (this.historyIndex < this.history.length - 1) {
            this.historyIndex++;
            const state = JSON.parse(this.history[this.historyIndex]);
            this.importWorkflow(state);
        }
    }
    
    // ===== AUTO-SAVE =====
    
    autoSave() {
        const workflow = this.exportWorkflow();
        localStorage.setItem('workflow_autosave', JSON.stringify(workflow));
    }
    
    loadAutoSave() {
        const saved = localStorage.getItem('workflow_autosave');
        if (saved) {
            try {
                const workflow = JSON.parse(saved);
                this.importWorkflow(workflow);
                return true;
            } catch (error) {
                console.error('Error loading auto-save:', error);
            }
        }
        return false;
    }
}

// ===== INITIALIZATION =====
let workflowBuilder;

document.addEventListener('DOMContentLoaded', function() {
    const canvas = document.getElementById('workflow-canvas');
    if (canvas) {
        workflowBuilder = new WorkflowBuilder('workflow-canvas', {
            gridSize: 20,
            snapToGrid: true,
            autoSave: true,
            autoSaveInterval: 30000
        });
        
        // Make globally available
        window.workflowBuilder = workflowBuilder;
        
        console.log('Workflow Builder initialized');
    }
});

// ===== EXPORT =====
if (typeof module !== 'undefined' && module.exports) {
    module.exports = WorkflowBuilder;
}