# Connect by Snash Development Guide

## Overview

This comprehensive development guide covers everything you need to know to contribute to, extend, or customize the Connect by Snash framework. Whether you're building custom agents, creating integrations, or contributing to the core platform, this guide will help you get started quickly and follow best practices.

## Table of Contents

1. [Development Environment Setup](#development-environment-setup)
2. [Project Structure](#project-structure)
3. [Core Architecture](#core-architecture)
4. [Development Workflow](#development-workflow)
5. [Building Custom Agents](#building-custom-agents)
6. [Creating Integrations](#creating-integrations)
7. [Frontend Development](#frontend-development)
8. [Backend Development](#backend-development)
9. [Testing](#testing)
10. [Code Style and Standards](#code-style-and-standards)
11. [Contributing](#contributing)
12. [Debugging](#debugging)

## Development Environment Setup

### Prerequisites

#### System Requirements

- **Operating System**: Linux (Ubuntu 20.04+), macOS (10.15+), or Windows 10+ with WSL2
- **Python**: 3.11 or higher
- **Node.js**: 18.0 or higher
- **Git**: 2.30 or higher
- **Docker**: 24.0 or higher (optional but recommended)
- **IDE**: VS Code, PyCharm, or similar with Python support

#### Required Tools

```bash
# Python package manager
pip install --upgrade pip setuptools wheel

# Node.js package manager
npm install -g npm@latest

# Development tools
npm install -g nodemon concurrently

# Database tools (optional)
sudo apt-get install postgresql-client redis-tools
```

### Local Setup

#### 1. Clone Repository

```bash
# Clone the repository
git clone https://github.com/snash-world/connect-by-snash.git
cd connect-by-snash

# Create and switch to development branch
git checkout -b feature/your-feature-name
```

#### 2. Python Environment

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Linux/macOS:
source venv/bin/activate
# On Windows:
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt

# Install pre-commit hooks
pre-commit install
```

#### 3. Node.js Environment

```bash
# Navigate to frontend directory
cd frontend

# Install dependencies
npm install

# Return to root directory
cd ..
```

#### 4. Environment Configuration

```bash
# Copy environment template
cp .env.example .env.development

# Edit configuration
nano .env.development
```

```bash
# .env.development
APP_ENV=development
APP_DEBUG=true
APP_SECRET_KEY=dev-secret-key-change-in-production
DATABASE_URL=postgresql://snash:password@localhost:5432/connect_by_snash_dev
REDIS_URL=redis://localhost:6379/0
LOG_LEVEL=DEBUG

# API Keys (get from respective providers)
OPENAI_API_KEY=your-openai-api-key
ANTHROPIC_API_KEY=your-anthropic-api-key
GOOGLE_API_KEY=your-google-api-key

# Development settings
HOT_RELOAD=true
AUTO_MIGRATE=true
SEED_DATA=true
```

#### 5. Database Setup

```bash
# Start PostgreSQL and Redis with Docker
docker-compose -f docker-compose.dev.yml up -d postgres redis

# Or install locally
# PostgreSQL
sudo apt-get install postgresql postgresql-contrib
sudo -u postgres createuser -s snash
sudo -u postgres createdb connect_by_snash_dev

# Redis
sudo apt-get install redis-server
```

#### 6. Initialize Database

```bash
# Run migrations
python -m alembic upgrade head

# Seed development data
python scripts/seed_dev_data.py
```

#### 7. Start Development Servers

```bash
# Start all services
npm run dev

# Or start individually
# Backend
python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

# Frontend
cd frontend && npm run dev

# Background workers
celery -A backend.workers worker --loglevel=info
```

### IDE Configuration

#### VS Code Settings

```json
// .vscode/settings.json
{
  "python.defaultInterpreterPath": "./venv/bin/python",
  "python.linting.enabled": true,
  "python.linting.pylintEnabled": false,
  "python.linting.flake8Enabled": true,
  "python.linting.mypyEnabled": true,
  "python.formatting.provider": "black",
  "python.sortImports.args": ["--profile", "black"],
  "editor.formatOnSave": true,
  "editor.codeActionsOnSave": {
    "source.organizeImports": true
  },
  "files.exclude": {
    "**/__pycache__": true,
    "**/*.pyc": true,
    "**/node_modules": true,
    "**/.pytest_cache": true
  }
}
```

#### VS Code Extensions

```json
// .vscode/extensions.json
{
  "recommendations": [
    "ms-python.python",
    "ms-python.flake8",
    "ms-python.mypy-type-checker",
    "ms-python.black-formatter",
    "ms-python.isort",
    "bradlc.vscode-tailwindcss",
    "esbenp.prettier-vscode",
    "ms-vscode.vscode-typescript-next",
    "ms-vscode-remote.remote-containers",
    "github.copilot"
  ]
}
```

## Project Structure

```
connect-by-snash/
├── backend/                    # Python backend
│   ├── agents/                # Agent implementations
│   │   ├── base.py           # Base agent class
│   │   ├── llm_agent.py      # LLM-powered agents
│   │   └── custom/           # Custom agent implementations
│   ├── api/                  # FastAPI routes
│   │   ├── v1/              # API version 1
│   │   │   ├── agents.py    # Agent endpoints
│   │   │   ├── workflows.py # Workflow endpoints
│   │   │   └── auth.py      # Authentication endpoints
│   │   └── middleware/      # Custom middleware
│   ├── core/                # Core functionality
│   │   ├── config.py        # Configuration management
│   │   ├── database.py      # Database connections
│   │   ├── security.py      # Security utilities
│   │   └── exceptions.py    # Custom exceptions
│   ├── models/              # Database models
│   │   ├── agent.py         # Agent models
│   │   ├── workflow.py      # Workflow models
│   │   └── user.py          # User models
│   ├── services/            # Business logic
│   │   ├── agent_service.py # Agent management
│   │   ├── workflow_service.py # Workflow execution
│   │   └── integration_service.py # External integrations
│   ├── workers/             # Background tasks
│   │   ├── celery_app.py    # Celery configuration
│   │   └── tasks.py         # Task definitions
│   ├── monitoring/          # Monitoring and observability
│   ├── deployment/          # Deployment utilities
│   ├── security/            # Security implementations
│   ├── rag/                 # RAG system
│   └── main.py              # FastAPI application
├── frontend/                # React frontend
│   ├── src/
│   │   ├── components/      # Reusable components
│   │   ├── pages/           # Page components
│   │   ├── hooks/           # Custom React hooks
│   │   ├── services/        # API services
│   │   ├── store/           # State management
│   │   ├── utils/           # Utility functions
│   │   └── types/           # TypeScript types
│   ├── public/              # Static assets
│   └── package.json         # Node.js dependencies
├── tests/                   # Test suites
│   ├── unit/                # Unit tests
│   ├── integration/         # Integration tests
│   ├── e2e/                 # End-to-end tests
│   └── fixtures/            # Test fixtures
├── docs/                    # Documentation
├── scripts/                 # Utility scripts
├── docker/                  # Docker configurations
├── k8s/                     # Kubernetes manifests
├── .github/                 # GitHub workflows
├── requirements.txt         # Python dependencies
├── requirements-dev.txt     # Development dependencies
├── package.json             # Node.js scripts
├── docker-compose.yml       # Docker Compose
├── docker-compose.dev.yml   # Development Docker Compose
└── README.md                # Project overview
```

## Core Architecture

### Backend Architecture

#### FastAPI Application Structure

```python
# backend/main.py
from fastapi import FastAPI, Middleware
from fastapi.middleware.cors import CORSMiddleware
from backend.api.v1 import agents, workflows, auth
from backend.core.config import settings
from backend.core.database import engine
from backend.models import Base

# Create FastAPI app
app = FastAPI(
    title="Connect by Snash API",
    description="Enterprise AI-powered automation platform",
    version="1.0.0",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_HOSTS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(agents.router, prefix="/api/v1/agents", tags=["agents"])
app.include_router(workflows.router, prefix="/api/v1/workflows", tags=["workflows"])

# Create database tables
@app.on_event("startup")
async def startup_event():
    Base.metadata.create_all(bind=engine)

@app.get("/health")
async def health_check():
    return {"status": "healthy", "version": "1.0.0"}
```

#### Database Models

```python
# backend/models/agent.py
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func

Base = declarative_base()

class Agent(Base):
    __tablename__ = "agents"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text)
    agent_type = Column(String(100), nullable=False)
    configuration = Column(JSON)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    def __repr__(self):
        return f"<Agent(id={self.id}, name='{self.name}', type='{self.agent_type}')>"
```

#### Service Layer

```python
# backend/services/agent_service.py
from typing import List, Optional
from sqlalchemy.orm import Session
from backend.models.agent import Agent
from backend.agents.factory import AgentFactory
from backend.core.exceptions import AgentNotFoundError

class AgentService:
    def __init__(self, db: Session):
        self.db = db
        self.agent_factory = AgentFactory()
    
    async def create_agent(self, agent_data: dict) -> Agent:
        """Create a new agent instance."""
        # Validate agent configuration
        agent_class = self.agent_factory.get_agent_class(agent_data["agent_type"])
        agent_class.validate_configuration(agent_data["configuration"])
        
        # Create database record
        db_agent = Agent(**agent_data)
        self.db.add(db_agent)
        self.db.commit()
        self.db.refresh(db_agent)
        
        return db_agent
    
    async def get_agent(self, agent_id: int) -> Agent:
        """Get agent by ID."""
        agent = self.db.query(Agent).filter(Agent.id == agent_id).first()
        if not agent:
            raise AgentNotFoundError(f"Agent with ID {agent_id} not found")
        return agent
    
    async def list_agents(self, skip: int = 0, limit: int = 100) -> List[Agent]:
        """List all agents with pagination."""
        return self.db.query(Agent).offset(skip).limit(limit).all()
    
    async def execute_agent(self, agent_id: int, input_data: dict) -> dict:
        """Execute an agent with given input."""
        db_agent = await self.get_agent(agent_id)
        
        # Create agent instance
        agent_instance = self.agent_factory.create_agent(
            db_agent.agent_type,
            db_agent.configuration
        )
        
        # Execute agent
        result = await agent_instance.execute(input_data)
        return result
```

### Frontend Architecture

#### React Component Structure

```typescript
// frontend/src/components/AgentCard.tsx
import React from 'react';
import { Agent } from '../types/agent';
import { Button } from './ui/Button';
import { Badge } from './ui/Badge';

interface AgentCardProps {
  agent: Agent;
  onExecute: (agentId: number) => void;
  onEdit: (agentId: number) => void;
  onDelete: (agentId: number) => void;
}

export const AgentCard: React.FC<AgentCardProps> = ({
  agent,
  onExecute,
  onEdit,
  onDelete,
}) => {
  return (
    <div className="bg-white rounded-lg shadow-md p-6 hover:shadow-lg transition-shadow">
      <div className="flex justify-between items-start mb-4">
        <h3 className="text-lg font-semibold text-gray-900">{agent.name}</h3>
        <Badge variant={agent.is_active ? 'success' : 'secondary'}>
          {agent.is_active ? 'Active' : 'Inactive'}
        </Badge>
      </div>
      
      <p className="text-gray-600 mb-4">{agent.description}</p>
      
      <div className="flex justify-between items-center">
        <span className="text-sm text-gray-500">
          Type: {agent.agent_type}
        </span>
        
        <div className="flex space-x-2">
          <Button
            variant="primary"
            size="sm"
            onClick={() => onExecute(agent.id)}
          >
            Execute
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => onEdit(agent.id)}
          >
            Edit
          </Button>
          <Button
            variant="danger"
            size="sm"
            onClick={() => onDelete(agent.id)}
          >
            Delete
          </Button>
        </div>
      </div>
    </div>
  );
};
```

#### State Management with Zustand

```typescript
// frontend/src/store/agentStore.ts
import { create } from 'zustand';
import { Agent } from '../types/agent';
import { agentService } from '../services/agentService';

interface AgentState {
  agents: Agent[];
  loading: boolean;
  error: string | null;
  
  // Actions
  fetchAgents: () => Promise<void>;
  createAgent: (agentData: Partial<Agent>) => Promise<void>;
  updateAgent: (id: number, agentData: Partial<Agent>) => Promise<void>;
  deleteAgent: (id: number) => Promise<void>;
  executeAgent: (id: number, input: any) => Promise<any>;
}

export const useAgentStore = create<AgentState>((set, get) => ({
  agents: [],
  loading: false,
  error: null,
  
  fetchAgents: async () => {
    set({ loading: true, error: null });
    try {
      const agents = await agentService.getAgents();
      set({ agents, loading: false });
    } catch (error) {
      set({ error: error.message, loading: false });
    }
  },
  
  createAgent: async (agentData) => {
    set({ loading: true, error: null });
    try {
      const newAgent = await agentService.createAgent(agentData);
      set(state => ({
        agents: [...state.agents, newAgent],
        loading: false
      }));
    } catch (error) {
      set({ error: error.message, loading: false });
    }
  },
  
  executeAgent: async (id, input) => {
    try {
      return await agentService.executeAgent(id, input);
    } catch (error) {
      set({ error: error.message });
      throw error;
    }
  },
}));
```

## Development Workflow

### Git Workflow

#### Branch Naming Convention

```bash
# Feature branches
feature/agent-management
feature/workflow-builder
feature/integration-slack

# Bug fix branches
bugfix/agent-execution-error
bugfix/ui-responsive-issues

# Hotfix branches
hotfix/security-vulnerability
hotfix/critical-bug

# Release branches
release/v1.2.0
```

#### Commit Message Format

```bash
# Format: <type>(<scope>): <description>

# Examples
feat(agents): add custom agent creation functionality
fix(api): resolve authentication token validation issue
docs(readme): update installation instructions
test(agents): add unit tests for agent execution
refactor(database): optimize query performance
style(frontend): fix linting issues in components
```

#### Pull Request Process

1. **Create Feature Branch**
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **Make Changes and Commit**
   ```bash
   git add .
   git commit -m "feat(scope): description of changes"
   ```

3. **Push Branch**
   ```bash
   git push origin feature/your-feature-name
   ```

4. **Create Pull Request**
   - Use the PR template
   - Add appropriate labels
   - Request reviews from team members
   - Ensure CI/CD checks pass

5. **Code Review Process**
   - Address reviewer feedback
   - Update documentation if needed
   - Ensure tests pass

6. **Merge**
   - Squash and merge for feature branches
   - Use merge commit for release branches

### Development Scripts

```json
// package.json
{
  "scripts": {
    "dev": "concurrently \"npm run dev:backend\" \"npm run dev:frontend\"",
    "dev:backend": "python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000",
    "dev:frontend": "cd frontend && npm run dev",
    "test": "pytest tests/ && cd frontend && npm test",
    "test:backend": "pytest tests/",
    "test:frontend": "cd frontend && npm test",
    "lint": "flake8 backend/ && cd frontend && npm run lint",
    "format": "black backend/ && cd frontend && npm run format",
    "build": "cd frontend && npm run build",
    "docker:dev": "docker-compose -f docker-compose.dev.yml up",
    "docker:prod": "docker-compose up",
    "migrate": "alembic upgrade head",
    "seed": "python scripts/seed_dev_data.py"
  }
}
```

## Building Custom Agents

### Base Agent Class

```python
# backend/agents/base.py
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
import logging

logger = logging.getLogger(__name__)

class AgentConfig(BaseModel):
    """Base configuration for all agents."""
    name: str = Field(..., description="Agent name")
    description: Optional[str] = Field(None, description="Agent description")
    timeout: int = Field(300, description="Execution timeout in seconds")
    max_retries: int = Field(3, description="Maximum retry attempts")
    
class AgentResult(BaseModel):
    """Standard agent execution result."""
    success: bool
    data: Any = None
    error: Optional[str] = None
    execution_time: float
    metadata: Dict[str, Any] = Field(default_factory=dict)

class BaseAgent(ABC):
    """Base class for all agents."""
    
    def __init__(self, config: AgentConfig):
        self.config = config
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
    
    @abstractmethod
    async def execute(self, input_data: Dict[str, Any]) -> AgentResult:
        """Execute the agent with given input data."""
        pass
    
    @classmethod
    @abstractmethod
    def validate_configuration(cls, config: Dict[str, Any]) -> bool:
        """Validate agent configuration."""
        pass
    
    @abstractmethod
    def get_schema(self) -> Dict[str, Any]:
        """Get input/output schema for the agent."""
        pass
    
    async def pre_execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Pre-execution hook. Override if needed."""
        return input_data
    
    async def post_execute(self, result: AgentResult) -> AgentResult:
        """Post-execution hook. Override if needed."""
        return result
```

### Custom Agent Implementation

```python
# backend/agents/custom/data_processor.py
import asyncio
import time
from typing import Any, Dict, List
from backend.agents.base import BaseAgent, AgentConfig, AgentResult
from pydantic import BaseModel, Field

class DataProcessorConfig(AgentConfig):
    """Configuration for data processor agent."""
    processing_type: str = Field(..., description="Type of processing to perform")
    batch_size: int = Field(100, description="Batch size for processing")
    parallel_workers: int = Field(4, description="Number of parallel workers")

class DataProcessorAgent(BaseAgent):
    """Agent for processing data in batches."""
    
    def __init__(self, config: DataProcessorConfig):
        super().__init__(config)
        self.config = config
    
    async def execute(self, input_data: Dict[str, Any]) -> AgentResult:
        """Execute data processing."""
        start_time = time.time()
        
        try:
            # Pre-execution validation
            input_data = await self.pre_execute(input_data)
            
            # Extract data to process
            data_items = input_data.get("data", [])
            if not data_items:
                raise ValueError("No data provided for processing")
            
            # Process data in batches
            results = await self._process_in_batches(data_items)
            
            # Create result
            result = AgentResult(
                success=True,
                data={
                    "processed_items": len(results),
                    "results": results,
                    "processing_type": self.config.processing_type
                },
                execution_time=time.time() - start_time,
                metadata={
                    "batch_size": self.config.batch_size,
                    "parallel_workers": self.config.parallel_workers
                }
            )
            
            return await self.post_execute(result)
            
        except Exception as e:
            self.logger.error(f"Agent execution failed: {str(e)}")
            return AgentResult(
                success=False,
                error=str(e),
                execution_time=time.time() - start_time
            )
    
    async def _process_in_batches(self, data_items: List[Any]) -> List[Any]:
        """Process data items in parallel batches."""
        results = []
        
        # Split data into batches
        batches = [
            data_items[i:i + self.config.batch_size]
            for i in range(0, len(data_items), self.config.batch_size)
        ]
        
        # Process batches in parallel
        semaphore = asyncio.Semaphore(self.config.parallel_workers)
        
        async def process_batch(batch):
            async with semaphore:
                return await self._process_batch(batch)
        
        batch_results = await asyncio.gather(
            *[process_batch(batch) for batch in batches]
        )
        
        # Flatten results
        for batch_result in batch_results:
            results.extend(batch_result)
        
        return results
    
    async def _process_batch(self, batch: List[Any]) -> List[Any]:
        """Process a single batch of data."""
        processed_items = []
        
        for item in batch:
            # Simulate processing based on type
            if self.config.processing_type == "uppercase":
                processed_item = str(item).upper()
            elif self.config.processing_type == "reverse":
                processed_item = str(item)[::-1]
            elif self.config.processing_type == "length":
                processed_item = len(str(item))
            else:
                processed_item = item
            
            processed_items.append(processed_item)
            
            # Small delay to simulate processing time
            await asyncio.sleep(0.01)
        
        return processed_items
    
    @classmethod
    def validate_configuration(cls, config: Dict[str, Any]) -> bool:
        """Validate agent configuration."""
        try:
            DataProcessorConfig(**config)
            return True
        except Exception as e:
            logger.error(f"Configuration validation failed: {e}")
            return False
    
    def get_schema(self) -> Dict[str, Any]:
        """Get input/output schema."""
        return {
            "input": {
                "type": "object",
                "properties": {
                    "data": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Array of data items to process"
                    }
                },
                "required": ["data"]
            },
            "output": {
                "type": "object",
                "properties": {
                    "success": {"type": "boolean"},
                    "data": {
                        "type": "object",
                        "properties": {
                            "processed_items": {"type": "integer"},
                            "results": {"type": "array"},
                            "processing_type": {"type": "string"}
                        }
                    },
                    "execution_time": {"type": "number"},
                    "error": {"type": "string"}
                }
            }
        }
```

### Agent Factory

```python
# backend/agents/factory.py
from typing import Dict, Type
from backend.agents.base import BaseAgent
from backend.agents.llm_agent import LLMAgent
from backend.agents.custom.data_processor import DataProcessorAgent

class AgentFactory:
    """Factory for creating agent instances."""
    
    _agent_classes: Dict[str, Type[BaseAgent]] = {
        "llm": LLMAgent,
        "data_processor": DataProcessorAgent,
    }
    
    @classmethod
    def register_agent(cls, agent_type: str, agent_class: Type[BaseAgent]):
        """Register a new agent type."""
        cls._agent_classes[agent_type] = agent_class
    
    @classmethod
    def get_agent_class(cls, agent_type: str) -> Type[BaseAgent]:
        """Get agent class by type."""
        if agent_type not in cls._agent_classes:
            raise ValueError(f"Unknown agent type: {agent_type}")
        return cls._agent_classes[agent_type]
    
    @classmethod
    def create_agent(cls, agent_type: str, config: Dict) -> BaseAgent:
        """Create agent instance."""
        agent_class = cls.get_agent_class(agent_type)
        return agent_class(config)
    
    @classmethod
    def list_agent_types(cls) -> List[str]:
        """List all available agent types."""
        return list(cls._agent_classes.keys())
```

## Creating Integrations

### Base Integration Class

```python
# backend/integrations/base.py
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
import aiohttp
import logging

logger = logging.getLogger(__name__)

class IntegrationConfig(BaseModel):
    """Base configuration for integrations."""
    name: str = Field(..., description="Integration name")
    api_key: Optional[str] = Field(None, description="API key for authentication")
    base_url: Optional[str] = Field(None, description="Base URL for API")
    timeout: int = Field(30, description="Request timeout in seconds")
    max_retries: int = Field(3, description="Maximum retry attempts")

class BaseIntegration(ABC):
    """Base class for all integrations."""
    
    def __init__(self, config: IntegrationConfig):
        self.config = config
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def __aenter__(self):
        """Async context manager entry."""
        await self.connect()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.disconnect()
    
    async def connect(self):
        """Initialize connection."""
        if not self.session:
            timeout = aiohttp.ClientTimeout(total=self.config.timeout)
            self.session = aiohttp.ClientSession(timeout=timeout)
    
    async def disconnect(self):
        """Close connection."""
        if self.session:
            await self.session.close()
            self.session = None
    
    @abstractmethod
    async def test_connection(self) -> bool:
        """Test the integration connection."""
        pass
    
    @abstractmethod
    def get_capabilities(self) -> List[str]:
        """Get list of integration capabilities."""
        pass
```

### Slack Integration Example

```python
# backend/integrations/slack.py
import json
from typing import Any, Dict, List, Optional
from backend.integrations.base import BaseIntegration, IntegrationConfig
from pydantic import Field

class SlackConfig(IntegrationConfig):
    """Slack integration configuration."""
    bot_token: str = Field(..., description="Slack bot token")
    signing_secret: Optional[str] = Field(None, description="Slack signing secret")
    
class SlackIntegration(BaseIntegration):
    """Slack integration for sending messages and managing channels."""
    
    def __init__(self, config: SlackConfig):
        super().__init__(config)
        self.config = config
        self.base_url = "https://slack.com/api"
    
    async def test_connection(self) -> bool:
        """Test Slack API connection."""
        try:
            response = await self._make_request("auth.test")
            return response.get("ok", False)
        except Exception as e:
            self.logger.error(f"Connection test failed: {e}")
            return False
    
    def get_capabilities(self) -> List[str]:
        """Get Slack integration capabilities."""
        return [
            "send_message",
            "create_channel",
            "list_channels",
            "upload_file",
            "get_user_info",
            "set_status"
        ]
    
    async def send_message(
        self,
        channel: str,
        text: str,
        attachments: Optional[List[Dict]] = None,
        blocks: Optional[List[Dict]] = None
    ) -> Dict[str, Any]:
        """Send a message to a Slack channel."""
        payload = {
            "channel": channel,
            "text": text
        }
        
        if attachments:
            payload["attachments"] = attachments
        
        if blocks:
            payload["blocks"] = blocks
        
        return await self._make_request("chat.postMessage", payload)
    
    async def create_channel(
        self,
        name: str,
        is_private: bool = False
    ) -> Dict[str, Any]:
        """Create a new Slack channel."""
        method = "conversations.create"
        payload = {
            "name": name,
            "is_private": is_private
        }
        
        return await self._make_request(method, payload)
    
    async def list_channels(
        self,
        types: str = "public_channel,private_channel"
    ) -> Dict[str, Any]:
        """List Slack channels."""
        payload = {"types": types}
        return await self._make_request("conversations.list", payload)
    
    async def upload_file(
        self,
        channels: str,
        file_path: str,
        filename: Optional[str] = None,
        title: Optional[str] = None,
        initial_comment: Optional[str] = None
    ) -> Dict[str, Any]:
        """Upload a file to Slack."""
        data = aiohttp.FormData()
        data.add_field("channels", channels)
        
        if filename:
            data.add_field("filename", filename)
        if title:
            data.add_field("title", title)
        if initial_comment:
            data.add_field("initial_comment", initial_comment)
        
        with open(file_path, "rb") as f:
            data.add_field("file", f, filename=filename or file_path)
            
            headers = {"Authorization": f"Bearer {self.config.bot_token}"}
            
            async with self.session.post(
                f"{self.base_url}/files.upload",
                data=data,
                headers=headers
            ) as response:
                return await response.json()
    
    async def _make_request(
        self,
        method: str,
        payload: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Make authenticated request to Slack API."""
        url = f"{self.base_url}/{method}"
        headers = {
            "Authorization": f"Bearer {self.config.bot_token}",
            "Content-Type": "application/json"
        }
        
        async with self.session.post(
            url,
            json=payload or {},
            headers=headers
        ) as response:
            result = await response.json()
            
            if not result.get("ok"):
                error = result.get("error", "Unknown error")
                raise Exception(f"Slack API error: {error}")
            
            return result
```

## Frontend Development

### Component Development

#### UI Component Library

```typescript
// frontend/src/components/ui/Button.tsx
import React from 'react';
import { cn } from '../../utils/cn';

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'danger' | 'ghost';
  size?: 'sm' | 'md' | 'lg';
  loading?: boolean;
  children: React.ReactNode;
}

const buttonVariants = {
  primary: 'bg-blue-600 hover:bg-blue-700 text-white',
  secondary: 'bg-gray-200 hover:bg-gray-300 text-gray-900',
  danger: 'bg-red-600 hover:bg-red-700 text-white',
  ghost: 'hover:bg-gray-100 text-gray-700',
};

const buttonSizes = {
  sm: 'px-3 py-1.5 text-sm',
  md: 'px-4 py-2 text-base',
  lg: 'px-6 py-3 text-lg',
};

export const Button: React.FC<ButtonProps> = ({
  variant = 'primary',
  size = 'md',
  loading = false,
  className,
  children,
  disabled,
  ...props
}) => {
  return (
    <button
      className={cn(
        'inline-flex items-center justify-center rounded-md font-medium transition-colors',
        'focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500',
        'disabled:opacity-50 disabled:cursor-not-allowed',
        buttonVariants[variant],
        buttonSizes[size],
        className
      )}
      disabled={disabled || loading}
      {...props}
    >
      {loading && (
        <svg
          className="animate-spin -ml-1 mr-2 h-4 w-4"
          fill="none"
          viewBox="0 0 24 24"
        >
          <circle
            className="opacity-25"
            cx="12"
            cy="12"
            r="10"
            stroke="currentColor"
            strokeWidth="4"
          />
          <path
            className="opacity-75"
            fill="currentColor"
            d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
          />
        </svg>
      )}
      {children}
    </button>
  );
};
```

#### Form Components

```typescript
// frontend/src/components/forms/AgentForm.tsx
import React from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Button } from '../ui/Button';
import { Input } from '../ui/Input';
import { Textarea } from '../ui/Textarea';
import { Select } from '../ui/Select';
import { Agent } from '../../types/agent';

const agentSchema = z.object({
  name: z.string().min(1, 'Name is required').max(255, 'Name too long'),
  description: z.string().optional(),
  agent_type: z.string().min(1, 'Agent type is required'),
  configuration: z.record(z.any()).optional(),
});

type AgentFormData = z.infer<typeof agentSchema>;

interface AgentFormProps {
  agent?: Agent;
  onSubmit: (data: AgentFormData) => Promise<void>;
  onCancel: () => void;
  loading?: boolean;
}

const agentTypes = [
  { value: 'llm', label: 'LLM Agent' },
  { value: 'data_processor', label: 'Data Processor' },
  { value: 'webhook', label: 'Webhook Agent' },
];

export const AgentForm: React.FC<AgentFormProps> = ({
  agent,
  onSubmit,
  onCancel,
  loading = false,
}) => {
  const {
    register,
    handleSubmit,
    formState: { errors },
    watch,
  } = useForm<AgentFormData>({
    resolver: zodResolver(agentSchema),
    defaultValues: agent || {
      name: '',
      description: '',
      agent_type: '',
      configuration: {},
    },
  });

  const selectedAgentType = watch('agent_type');

  const renderConfigurationFields = () => {
    switch (selectedAgentType) {
      case 'llm':
        return (
          <div className="space-y-4">
            <Input
              label="Model"
              {...register('configuration.model')}
              placeholder="gpt-4"
            />
            <Input
              label="Temperature"
              type="number"
              step="0.1"
              min="0"
              max="2"
              {...register('configuration.temperature')}
              placeholder="0.7"
            />
          </div>
        );
      case 'data_processor':
        return (
          <div className="space-y-4">
            <Select
              label="Processing Type"
              {...register('configuration.processing_type')}
              options={[
                { value: 'uppercase', label: 'Uppercase' },
                { value: 'reverse', label: 'Reverse' },
                { value: 'length', label: 'Length' },
              ]}
            />
            <Input
              label="Batch Size"
              type="number"
              {...register('configuration.batch_size')}
              placeholder="100"
            />
          </div>
        );
      default:
        return null;
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
      <div className="grid grid-cols-1 gap-6">
        <Input
          label="Name"
          {...register('name')}
          error={errors.name?.message}
          placeholder="Enter agent name"
        />

        <Textarea
          label="Description"
          {...register('description')}
          error={errors.description?.message}
          placeholder="Enter agent description"
          rows={3}
        />

        <Select
          label="Agent Type"
          {...register('agent_type')}
          error={errors.agent_type?.message}
          options={agentTypes}
          placeholder="Select agent type"
        />

        {selectedAgentType && (
          <div className="border-t pt-6">
            <h3 className="text-lg font-medium mb-4">Configuration</h3>
            {renderConfigurationFields()}
          </div>
        )}
      </div>

      <div className="flex justify-end space-x-3">
        <Button
          type="button"
          variant="secondary"
          onClick={onCancel}
          disabled={loading}
        >
          Cancel
        </Button>
        <Button type="submit" loading={loading}>
          {agent ? 'Update Agent' : 'Create Agent'}
        </Button>
      </div>
    </form>
  );
};
```

### API Service Layer

```typescript
// frontend/src/services/apiClient.ts
import axios, { AxiosInstance, AxiosRequestConfig, AxiosResponse } from 'axios';
import { useAuthStore } from '../store/authStore';

class ApiClient {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1',
      timeout: 30000,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    this.setupInterceptors();
  }

  private setupInterceptors() {
    // Request interceptor for auth token
    this.client.interceptors.request.use(
      (config) => {
        const token = useAuthStore.getState().token;
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => Promise.reject(error)
    );

    // Response interceptor for error handling
    this.client.interceptors.response.use(
      (response) => response,
      (error) => {
        if (error.response?.status === 401) {
          useAuthStore.getState().logout();
          window.location.href = '/login';
        }
        return Promise.reject(error);
      }
    );
  }

  async get<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
    const response: AxiosResponse<T> = await this.client.get(url, config);
    return response.data;
  }

  async post<T>(url: string, data?: any, config?: AxiosRequestConfig): Promise<T> {
    const response: AxiosResponse<T> = await this.client.post(url, data, config);
    return response.data;
  }

  async put<T>(url: string, data?: any, config?: AxiosRequestConfig): Promise<T> {
    const response: AxiosResponse<T> = await this.client.put(url, data, config);
    return response.data;
  }

  async delete<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
    const response: AxiosResponse<T> = await this.client.delete(url, config);
    return response.data;
  }
}

export const apiClient = new ApiClient();
```

## Testing

### Backend Testing

#### Unit Tests

```python
# tests/unit/test_agents.py
import pytest
import asyncio
from unittest.mock import Mock, patch
from backend.agents.custom.data_processor import DataProcessorAgent, DataProcessorConfig
from backend.agents.base import AgentResult

class TestDataProcessorAgent:
    """Test suite for DataProcessorAgent."""
    
    @pytest.fixture
    def agent_config(self):
        """Create test agent configuration."""
        return DataProcessorConfig(
            name="test-processor",
            processing_type="uppercase",
            batch_size=2,
            parallel_workers=2
        )
    
    @pytest.fixture
    def agent(self, agent_config):
        """Create test agent instance."""
        return DataProcessorAgent(agent_config)
    
    @pytest.mark.asyncio
    async def test_execute_success(self, agent):
        """Test successful agent execution."""
        input_data = {"data": ["hello", "world", "test"]}
        
        result = await agent.execute(input_data)
        
        assert isinstance(result, AgentResult)
        assert result.success is True
        assert result.data["processed_items"] == 3
        assert result.data["results"] == ["HELLO", "WORLD", "TEST"]
        assert result.execution_time > 0
    
    @pytest.mark.asyncio
    async def test_execute_empty_data(self, agent):
        """Test execution with empty data."""
        input_data = {"data": []}
        
        result = await agent.execute(input_data)
        
        assert result.success is False
        assert "No data provided" in result.error
    
    @pytest.mark.asyncio
    async def test_execute_missing_data(self, agent):
        """Test execution with missing data key."""
        input_data = {}
        
        result = await agent.execute(input_data)
        
        assert result.success is False
        assert "No data provided" in result.error
    
    def test_validate_configuration_valid(self):
        """Test configuration validation with valid config."""
        config = {
            "name": "test",
            "processing_type": "uppercase",
            "batch_size": 10
        }
        
        assert DataProcessorAgent.validate_configuration(config) is True
    
    def test_validate_configuration_invalid(self):
        """Test configuration validation with invalid config."""
        config = {"name": "test"}  # Missing required fields
        
        assert DataProcessorAgent.validate_configuration(config) is False
    
    def test_get_schema(self, agent):
        """Test schema generation."""
        schema = agent.get_schema()
        
        assert "input" in schema
        assert "output" in schema
        assert "properties" in schema["input"]
        assert "data" in schema["input"]["properties"]
```

#### Integration Tests

```python
# tests/integration/test_api.py
import pytest
import asyncio
from httpx import AsyncClient
from backend.main import app
from backend.core.database import get_db
from tests.conftest import override_get_db

class TestAgentAPI:
    """Integration tests for Agent API endpoints."""
    
    @pytest.mark.asyncio
    async def test_create_agent(self, client: AsyncClient, auth_headers):
        """Test agent creation endpoint."""
        agent_data = {
            "name": "Test Agent",
            "description": "A test agent",
            "agent_type": "data_processor",
            "configuration": {
                "processing_type": "uppercase",
                "batch_size": 10
            }
        }
        
        response = await client.post(
            "/api/v1/agents/",
            json=agent_data,
            headers=auth_headers
        )
        
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == agent_data["name"]
        assert data["agent_type"] == agent_data["agent_type"]
        assert "id" in data
    
    @pytest.mark.asyncio
    async def test_get_agent(self, client: AsyncClient, auth_headers, sample_agent):
        """Test get agent endpoint."""
        response = await client.get(
            f"/api/v1/agents/{sample_agent.id}",
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == sample_agent.id
        assert data["name"] == sample_agent.name
    
    @pytest.mark.asyncio
    async def test_execute_agent(self, client: AsyncClient, auth_headers, sample_agent):
        """Test agent execution endpoint."""
        execution_data = {
            "input_data": {"data": ["hello", "world"]}
        }
        
        response = await client.post(
            f"/api/v1/agents/{sample_agent.id}/execute",
            json=execution_data,
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "data" in data
        assert "execution_time" in data
```

### Frontend Testing

#### Component Tests

```typescript
// frontend/src/components/__tests__/AgentCard.test.tsx
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { vi } from 'vitest';
import { AgentCard } from '../AgentCard';
import { Agent } from '../../types/agent';

const mockAgent: Agent = {
  id: 1,
  name: 'Test Agent',
  description: 'A test agent for testing',
  agent_type: 'data_processor',
  is_active: true,
  created_at: '2024-01-01T00:00:00Z',
  updated_at: '2024-01-01T00:00:00Z',
  configuration: {},
};

describe('AgentCard', () => {
  const mockOnExecute = vi.fn();
  const mockOnEdit = vi.fn();
  const mockOnDelete = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders agent information correctly', () => {
    render(
      <AgentCard
        agent={mockAgent}
        onExecute={mockOnExecute}
        onEdit={mockOnEdit}
        onDelete={mockOnDelete}
      />
    );

    expect(screen.getByText('Test Agent')).toBeInTheDocument();
    expect(screen.getByText('A test agent for testing')).toBeInTheDocument();
    expect(screen.getByText('Type: data_processor')).toBeInTheDocument();
    expect(screen.getByText('Active')).toBeInTheDocument();
  });

  it('calls onExecute when execute button is clicked', () => {
    render(
      <AgentCard
        agent={mockAgent}
        onExecute={mockOnExecute}
        onEdit={mockOnEdit}
        onDelete={mockOnDelete}
      />
    );

    fireEvent.click(screen.getByText('Execute'));
    expect(mockOnExecute).toHaveBeenCalledWith(1);
  });

  it('calls onEdit when edit button is clicked', () => {
    render(
      <AgentCard
        agent={mockAgent}
        onExecute={mockOnExecute}
        onEdit={mockOnEdit}
        onDelete={mockOnDelete}
      />
    );

    fireEvent.click(screen.getByText('Edit'));
    expect(mockOnEdit).toHaveBeenCalledWith(1);
  });

  it('calls onDelete when delete button is clicked', () => {
    render(
      <AgentCard
        agent={mockAgent}
        onExecute={mockOnExecute}
        onEdit={mockOnEdit}
        onDelete={mockOnDelete}
      />
    );

    fireEvent.click(screen.getByText('Delete'));
    expect(mockOnDelete).toHaveBeenCalledWith(1);
  });

  it('shows inactive badge for inactive agents', () => {
    const inactiveAgent = { ...mockAgent, is_active: false };
    
    render(
      <AgentCard
        agent={inactiveAgent}
        onExecute={mockOnExecute}
        onEdit={mockOnEdit}
        onDelete={mockOnDelete}
      />
    );

    expect(screen.getByText('Inactive')).toBeInTheDocument();
  });
});
```

#### E2E Tests

```typescript
// tests/e2e/agent-management.spec.ts
import { test, expect } from '@playwright/test';

test.describe('Agent Management', () => {
  test.beforeEach(async ({ page }) => {
    // Login before each test
    await page.goto('/login');
    await page.fill('[data-testid="email"]', 'test@example.com');
    await page.fill('[data-testid="password"]', 'password123');
    await page.click('[data-testid="login-button"]');
    await page.waitForURL('/dashboard');
  });

  test('should create a new agent', async ({ page }) => {
    // Navigate to agents page
    await page.click('[data-testid="agents-nav"]');
    await page.waitForURL('/agents');

    // Click create agent button
    await page.click('[data-testid="create-agent-button"]');

    // Fill out agent form
    await page.fill('[data-testid="agent-name"]', 'E2E Test Agent');
    await page.fill('[data-testid="agent-description"]', 'Agent created via E2E test');
    await page.selectOption('[data-testid="agent-type"]', 'data_processor');
    
    // Configure agent settings
    await page.selectOption('[data-testid="processing-type"]', 'uppercase');
    await page.fill('[data-testid="batch-size"]', '50');
    
    // Submit form
    await page.click('[data-testid="submit-button"]');
    
    // Verify agent was created
    await expect(page.locator('[data-testid="success-message"]')).toBeVisible();
    await expect(page.locator('text=E2E Test Agent')).toBeVisible();
  });

  test('should execute an agent', async ({ page }) => {
    // Navigate to agents page
    await page.click('[data-testid="agents-nav"]');
    await page.waitForURL('/agents');

    // Find and click execute button for first agent
    await page.click('[data-testid="agent-card"]:first-child [data-testid="execute-button"]');

    // Fill execution input
    await page.fill('[data-testid="execution-input"]', '{"data": ["hello", "world"]}');
    await page.click('[data-testid="execute-submit"]');

    // Verify execution result
    await expect(page.locator('[data-testid="execution-result"]')).toBeVisible();
    await expect(page.locator('text=HELLO')).toBeVisible();
    await expect(page.locator('text=WORLD')).toBeVisible();
  });

  test('should edit an agent', async ({ page }) => {
    // Navigate to agents page
    await page.click('[data-testid="agents-nav"]');
    await page.waitForURL('/agents');

    // Click edit button for first agent
    await page.click('[data-testid="agent-card"]:first-child [data-testid="edit-button"]');

    // Update agent name
    await page.fill('[data-testid="agent-name"]', 'Updated Agent Name');
    await page.click('[data-testid="submit-button"]');

    // Verify update
    await expect(page.locator('text=Updated Agent Name')).toBeVisible();
  });
});
```

### Test Configuration

#### Pytest Configuration

```ini
# pytest.ini
[tool:pytest]
minversion = 6.0
addopts = -ra -q --strict-markers --strict-config
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
markers =
    slow: marks tests as slow (deselect with '-m "not slow"')
    integration: marks tests as integration tests
    unit: marks tests as unit tests
    e2e: marks tests as end-to-end tests
filterwarnings =
    ignore::UserWarning
    ignore::DeprecationWarning
```

#### Vitest Configuration

```typescript
// frontend/vitest.config.ts
import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import path from 'path';

export default defineConfig({
  plugins: [react()],
  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    coverage: {
      reporter: ['text', 'json', 'html'],
      exclude: [
        'node_modules/',
        'src/test/',
        '**/*.d.ts',
        '**/*.config.*',
      ],
    },
  },
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
});
```

## Code Style and Standards

### Python Code Style

#### Black Configuration

```toml
# pyproject.toml
[tool.black]
line-length = 88
target-version = ['py311']
include = '\.pyi?$'
extend-exclude = '''
/(
  # directories
  \.eggs
  | \.git
  | \.hg
  | \.mypy_cache
  | \.tox
  | \.venv
  | build
  | dist
)/
'''
```

#### Flake8 Configuration

```ini
# .flake8
[flake8]
max-line-length = 88
extend-ignore = E203, E266, E501, W503
max-complexity = 10
select = B,C,E,F,W,T4,B9
exclude =
    .git,
    __pycache__,
    .venv,
    .eggs,
    *.egg,
    build,
    dist
```

#### MyPy Configuration

```ini
# mypy.ini
[mypy]
python_version = 3.11
warn_return_any = True
warn_unused_configs = True
disallow_untyped_defs = True
disallow_incomplete_defs = True
check_untyped_defs = True
disallow_untyped_decorators = True
no_implicit_optional = True
warn_redundant_casts = True
warn_unused_ignores = True
warn_no_return = True
warn_unreachable = True
strict_equality = True

[mypy-tests.*]
disallow_untyped_defs = False
```

### TypeScript Code Style

#### ESLint Configuration

```json
// frontend/.eslintrc.json
{
  "extends": [
    "eslint:recommended",
    "@typescript-eslint/recommended",
    "@typescript-eslint/recommended-requiring-type-checking",
    "plugin:react/recommended",
    "plugin:react-hooks/recommended",
    "prettier"
  ],
  "parser": "@typescript-eslint/parser",
  "parserOptions": {
    "ecmaVersion": "latest",
    "sourceType": "module",
    "project": "./tsconfig.json"
  },
  "plugins": ["@typescript-eslint", "react", "react-hooks"],
  "rules": {
    "@typescript-eslint/no-unused-vars": "error",
    "@typescript-eslint/explicit-function-return-type": "warn",
    "react/react-in-jsx-scope": "off",
    "react/prop-types": "off"
  },
  "settings": {
    "react": {
      "version": "detect"
    }
  }
}
```

#### Prettier Configuration

```json
// frontend/.prettierrc
{
  "semi": true,
  "trailingComma": "es5",
  "singleQuote": true,
  "printWidth": 80,
  "tabWidth": 2,
  "useTabs": false
}
```

### Pre-commit Hooks

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.4.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-added-large-files
      - id: check-merge-conflict

  - repo: https://github.com/psf/black
    rev: 23.3.0
    hooks:
      - id: black
        language_version: python3.11

  - repo: https://github.com/pycqa/flake8
    rev: 6.0.0
    hooks:
      - id: flake8

  - repo: https://github.com/pycqa/isort
    rev: 5.12.0
    hooks:
      - id: isort
        args: ["--profile", "black"]

  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.3.0
    hooks:
      - id: mypy
        additional_dependencies: [types-all]

  - repo: https://github.com/pre-commit/mirrors-prettier
    rev: v3.0.0
    hooks:
      - id: prettier
        files: \.(js|ts|jsx|tsx|json|css|md)$
```

## Contributing

### Contribution Guidelines

1. **Fork the Repository**
   ```bash
   git clone https://github.com/your-username/connect-by-snash.git
   cd connect-by-snash
   git remote add upstream https://github.com/snash-world/connect-by-snash.git
   ```

2. **Create Feature Branch**
   ```bash
   git checkout -b feature/your-feature-name
   ```

3. **Make Changes**
   - Follow code style guidelines
   - Add tests for new functionality
   - Update documentation as needed
   - Ensure all tests pass

4. **Commit Changes**
   ```bash
   git add .
   git commit -m "feat(scope): description of changes"
   ```

5. **Push and Create PR**
   ```bash
   git push origin feature/your-feature-name
   ```
   Then create a pull request on GitHub.

### Pull Request Template

```markdown
## Description
Brief description of changes made.

## Type of Change
- [ ] Bug fix (non-breaking change which fixes an issue)
- [ ] New feature (non-breaking change which adds functionality)
- [ ] Breaking change (fix or feature that would cause existing functionality to not work as expected)
- [ ] Documentation update

## Testing
- [ ] Unit tests pass
- [ ] Integration tests pass
- [ ] E2E tests pass
- [ ] Manual testing completed

## Checklist
- [ ] Code follows style guidelines
- [ ] Self-review completed
- [ ] Documentation updated
- [ ] Tests added/updated
- [ ] No breaking changes (or breaking changes documented)
```

## Debugging

### Backend Debugging

#### Using Python Debugger

```python
# Add breakpoint in code
import pdb; pdb.set_trace()

# Or use built-in breakpoint() (Python 3.7+)
breakpoint()
```

#### VS Code Debug Configuration

```json
// .vscode/launch.json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Python: FastAPI",
      "type": "python",
      "request": "launch",
      "program": "-m",
      "args": ["uvicorn", "backend.main:app", "--reload", "--host", "0.0.0.0", "--port", "8000"],
      "console": "integratedTerminal",
      "envFile": "${workspaceFolder}/.env.development",
      "cwd": "${workspaceFolder}"
    },
    {
      "name": "Python: Current File",
      "type": "python",
      "request": "launch",
      "program": "${file}",
      "console": "integratedTerminal",
      "envFile": "${workspaceFolder}/.env.development"
    }
  ]
}
```

#### Logging Configuration

```python
# backend/core/logging.py
import logging
import sys
from logging.handlers import RotatingFileHandler
from backend.core.config import settings

def setup_logging():
    """Configure application logging."""
    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    
    # File handler
    file_handler = RotatingFileHandler(
        'logs/app.log',
        maxBytes=10485760,  # 10MB
        backupCount=5
    )
    file_handler.setFormatter(formatter)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper()))
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)
    
    # Configure specific loggers
    logging.getLogger('uvicorn.access').setLevel(logging.WARNING)
    logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)
```

### Frontend Debugging

#### React Developer Tools

Install React Developer Tools browser extension for component inspection and state debugging.

#### Browser DevTools

```typescript
// Add debugging statements
console.log('Debug info:', data);
console.table(arrayData);
console.group('API Call');
console.log('Request:', request);
console.log('Response:', response);
console.groupEnd();

// Performance debugging
console.time('API Call');
// ... API call code
console.timeEnd('API Call');
```

#### VS Code Debug Configuration for Frontend

```json
// .vscode/launch.json (add to configurations array)
{
  "name": "Launch Chrome",
  "type": "chrome",
  "request": "launch",
  "url": "http://localhost:3000",
  "webRoot": "${workspaceFolder}/frontend/src",
  "sourceMapPathOverrides": {
    "webpack:///src/*": "${webRoot}/*"
  }
}
```

### Database Debugging

#### SQL Query Logging

```python
# Enable SQL query logging in development
from sqlalchemy import create_engine
from backend.core.config import settings

engine = create_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,  # Enable SQL logging in debug mode
    echo_pool=settings.DEBUG
)
```

#### Database Inspection

```bash
# Connect to PostgreSQL
psql -h localhost -U snash -d connect_by_snash_dev

# Useful queries
\dt  # List tables
\d agents  # Describe agents table
SELECT * FROM agents LIMIT 5;  # Sample data
EXPLAIN ANALYZE SELECT * FROM agents WHERE name ILIKE '%test%';  # Query plan
```

## Performance Optimization

### Backend Performance

#### Database Optimization

```python
# Use database indexes
from sqlalchemy import Index

class Agent(Base):
    __tablename__ = "agents"
    
    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    agent_type = Column(String(100), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Add indexes
    __table_args__ = (
        Index('idx_agent_name', 'name'),
        Index('idx_agent_type', 'agent_type'),
        Index('idx_agent_created_at', 'created_at'),
    )
```

#### Async/Await Best Practices

```python
# Use async/await for I/O operations
async def get_agents_with_stats(db: AsyncSession) -> List[Dict]:
    # Run queries concurrently
    agents_task = db.execute(select(Agent))
    stats_task = db.execute(select(func.count(Agent.id)))
    
    agents_result, stats_result = await asyncio.gather(
        agents_task,
        stats_task
    )
    
    agents = agents_result.scalars().all()
    total_count = stats_result.scalar()
    
    return {
        "agents": agents,
        "total_count": total_count
    }
```

### Frontend Performance

#### React Optimization

```typescript
// Use React.memo for expensive components
import React, { memo } from 'react';

interface ExpensiveComponentProps {
  data: ComplexData[];
  onUpdate: (id: string) => void;
}

export const ExpensiveComponent = memo<ExpensiveComponentProps>(({ data, onUpdate }) => {
  // Expensive rendering logic
  return (
    <div>
      {data.map(item => (
        <ComplexItem key={item.id} item={item} onUpdate={onUpdate} />
      ))}
    </div>
  );
});

// Use useMemo for expensive calculations
const processedData = useMemo(() => {
  return data.map(item => ({
    ...item,
    computed: expensiveCalculation(item)
  }));
}, [data]);

// Use useCallback for event handlers
const handleUpdate = useCallback((id: string) => {
  // Update logic
}, [/* dependencies */]);
```

#### Bundle Optimization

```typescript
// Code splitting with React.lazy
import { lazy, Suspense } from 'react';

const AgentManagement = lazy(() => import('./pages/AgentManagement'));
const WorkflowBuilder = lazy(() => import('./pages/WorkflowBuilder'));

function App() {
  return (
    <Router>
      <Suspense fallback={<div>Loading...</div>}>
        <Routes>
          <Route path="/agents" element={<AgentManagement />} />
          <Route path="/workflows" element={<WorkflowBuilder />} />
        </Routes>
      </Suspense>
    </Router>
  );
}
```

## Support and Resources

### Documentation

- [API Documentation](../api/README.md)
- [Security Guide](../security/README.md)
- [Deployment Guide](../deployment/README.md)
- [Architecture Overview](../architecture/README.md)

### Community

- **GitHub**: [https://github.com/snash-world/connect-by-snash](https://github.com/snash-world/connect-by-snash)
- **Discord**: [https://discord.gg/snash-world](https://discord.gg/snash-world)
- **Documentation**: [https://docs.snash.world](https://docs.snash.world)

### Professional Support

- **Enterprise Support**: enterprise@snash.world
- **Training**: training@snash.world
- **Consulting**: consulting@snash.world

### License

This project is licensed under the MIT License - see the [LICENSE](../../LICENSE) file for details.

---

**Happy coding! 🚀**

For questions or contributions, please reach out to our community or create an issue on GitHub.