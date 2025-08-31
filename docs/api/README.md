# Connect by Snash API Reference

## Overview

The Connect by Snash Framework provides a comprehensive RESTful API for managing agents, workflows, integrations, and system operations. All API endpoints are secured with enterprise-grade authentication and authorization.

## Base URL

```
Production: https://api.snash.world/v1
Development: http://localhost:8000/api/v1
```

## Authentication

### JWT Token Authentication

All API requests require a valid JWT token in the Authorization header:

```http
Authorization: Bearer <your-jwt-token>
```

### API Key Authentication

For service-to-service communication, use API key authentication:

```http
X-API-Key: <your-api-key>
```

### OAuth 2.0

For third-party integrations, OAuth 2.0 is supported:

```http
Authorization: Bearer <oauth-access-token>
```

## Rate Limiting

- **Standard Users**: 1000 requests per hour
- **Premium Users**: 10000 requests per hour
- **Enterprise Users**: Unlimited

Rate limit headers are included in all responses:

```http
X-RateLimit-Limit: 1000
X-RateLimit-Remaining: 999
X-RateLimit-Reset: 1640995200
```

## Response Format

All API responses follow a consistent JSON format:

### Success Response

```json
{
  "success": true,
  "data": {
    // Response data
  },
  "message": "Operation completed successfully",
  "timestamp": "2024-01-15T10:30:00Z",
  "request_id": "req_123456789"
}
```

### Error Response

```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid input parameters",
    "details": {
      "field": "email",
      "reason": "Invalid email format"
    }
  },
  "timestamp": "2024-01-15T10:30:00Z",
  "request_id": "req_123456789"
}
```

## Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `AUTHENTICATION_REQUIRED` | 401 | Authentication token required |
| `INVALID_TOKEN` | 401 | Invalid or expired token |
| `INSUFFICIENT_PERMISSIONS` | 403 | Insufficient permissions for operation |
| `RESOURCE_NOT_FOUND` | 404 | Requested resource not found |
| `VALIDATION_ERROR` | 400 | Request validation failed |
| `RATE_LIMIT_EXCEEDED` | 429 | Rate limit exceeded |
| `INTERNAL_ERROR` | 500 | Internal server error |
| `SERVICE_UNAVAILABLE` | 503 | Service temporarily unavailable |

## API Endpoints

### Authentication

#### POST /auth/login
Authenticate user and obtain JWT token.

**Request:**
```json
{
  "email": "user@example.com",
  "password": "secure_password",
  "mfa_code": "123456"
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "access_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
    "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
    "expires_in": 3600,
    "token_type": "Bearer",
    "user": {
      "id": "user_123",
      "email": "user@example.com",
      "name": "John Doe",
      "role": "admin"
    }
  }
}
```

#### POST /auth/refresh
Refresh JWT token using refresh token.

#### POST /auth/logout
Invalidate current session and tokens.

#### POST /auth/register
Register new user account.

### Agents

#### GET /agents
List all agents with filtering and pagination.

**Query Parameters:**
- `page` (int): Page number (default: 1)
- `limit` (int): Items per page (default: 20, max: 100)
- `status` (string): Filter by status (active, inactive, error)
- `type` (string): Filter by agent type
- `search` (string): Search by name or description

**Response:**
```json
{
  "success": true,
  "data": {
    "agents": [
      {
        "id": "agent_123",
        "name": "Data Processing Agent",
        "description": "Processes incoming data streams",
        "type": "data_processor",
        "status": "active",
        "version": "1.2.0",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-15T10:30:00Z",
        "config": {
          "max_concurrent_tasks": 10,
          "timeout": 300
        },
        "metrics": {
          "tasks_completed": 1250,
          "success_rate": 98.5,
          "avg_execution_time": 2.3
        }
      }
    ],
    "pagination": {
      "page": 1,
      "limit": 20,
      "total": 45,
      "pages": 3
    }
  }
}
```

#### POST /agents
Create a new agent.

**Request:**
```json
{
  "name": "New Agent",
  "description": "Agent description",
  "type": "custom",
  "config": {
    "max_concurrent_tasks": 5,
    "timeout": 120
  },
  "code": "# Agent implementation code",
  "requirements": ["requests", "pandas"]
}
```

#### GET /agents/{agent_id}
Get agent details by ID.

#### PUT /agents/{agent_id}
Update agent configuration.

#### DELETE /agents/{agent_id}
Delete agent.

#### POST /agents/{agent_id}/start
Start agent execution.

#### POST /agents/{agent_id}/stop
Stop agent execution.

#### GET /agents/{agent_id}/logs
Get agent execution logs.

#### GET /agents/{agent_id}/metrics
Get agent performance metrics.

### Workflows

#### GET /workflows
List all workflows.

**Response:**
```json
{
  "success": true,
  "data": {
    "workflows": [
      {
        "id": "workflow_123",
        "name": "Data Pipeline",
        "description": "Process and analyze data",
        "status": "active",
        "version": "2.1.0",
        "created_at": "2024-01-01T00:00:00Z",
        "steps": [
          {
            "id": "step_1",
            "name": "Data Ingestion",
            "type": "agent",
            "agent_id": "agent_123",
            "config": {}
          }
        ],
        "triggers": [
          {
            "type": "schedule",
            "config": {
              "cron": "0 */6 * * *"
            }
          }
        ],
        "metrics": {
          "executions": 150,
          "success_rate": 96.7,
          "avg_duration": 45.2
        }
      }
    ]
  }
}
```

#### POST /workflows
Create a new workflow.

#### GET /workflows/{workflow_id}
Get workflow details.

#### PUT /workflows/{workflow_id}
Update workflow.

#### DELETE /workflows/{workflow_id}
Delete workflow.

#### POST /workflows/{workflow_id}/execute
Execute workflow manually.

#### GET /workflows/{workflow_id}/executions
Get workflow execution history.

#### GET /workflows/{workflow_id}/executions/{execution_id}
Get specific execution details.

### Integrations

#### GET /integrations
List all integrations.

#### POST /integrations
Create new integration.

#### GET /integrations/{integration_id}
Get integration details.

#### PUT /integrations/{integration_id}
Update integration.

#### DELETE /integrations/{integration_id}
Delete integration.

#### POST /integrations/{integration_id}/test
Test integration connection.

### Monitoring

#### GET /monitoring/metrics
Get system metrics.

**Query Parameters:**
- `start_time` (ISO 8601): Start time for metrics
- `end_time` (ISO 8601): End time for metrics
- `metric_names` (array): Specific metrics to retrieve
- `aggregation` (string): Aggregation method (avg, sum, max, min)

**Response:**
```json
{
  "success": true,
  "data": {
    "metrics": [
      {
        "name": "system.cpu.usage",
        "unit": "percent",
        "data_points": [
          {
            "timestamp": "2024-01-15T10:00:00Z",
            "value": 45.2
          },
          {
            "timestamp": "2024-01-15T10:05:00Z",
            "value": 48.7
          }
        ]
      }
    ],
    "time_range": {
      "start": "2024-01-15T10:00:00Z",
      "end": "2024-01-15T11:00:00Z"
    }
  }
}
```

#### GET /monitoring/alerts
Get active alerts.

#### POST /monitoring/alerts
Create alert rule.

#### GET /monitoring/health
Get system health status.

**Response:**
```json
{
  "success": true,
  "data": {
    "status": "healthy",
    "checks": [
      {
        "name": "database",
        "status": "healthy",
        "response_time": 12.5,
        "last_check": "2024-01-15T10:30:00Z"
      },
      {
        "name": "redis",
        "status": "healthy",
        "response_time": 3.2,
        "last_check": "2024-01-15T10:30:00Z"
      }
    ],
    "uptime": 99.98,
    "version": "1.0.0"
  }
}
```

### Security

#### GET /security/audit-logs
Get audit logs.

#### GET /security/threats
Get detected threats.

#### POST /security/scan
Initiate security scan.

### System

#### GET /system/info
Get system information.

#### GET /system/status
Get system status.

#### POST /system/backup
Initiate system backup.

#### GET /system/backups
List available backups.

## WebSocket API

For real-time updates, Connect by Snash provides WebSocket endpoints:

### Connection

```javascript
const ws = new WebSocket('ws://localhost:8000/ws/v1');

// Authentication
ws.send(JSON.stringify({
  type: 'auth',
  token: 'your-jwt-token'
}));
```

### Subscriptions

```javascript
// Subscribe to agent status updates
ws.send(JSON.stringify({
  type: 'subscribe',
  channel: 'agents.status',
  filters: {
    agent_ids: ['agent_123', 'agent_456']
  }
}));

// Subscribe to workflow executions
ws.send(JSON.stringify({
  type: 'subscribe',
  channel: 'workflows.executions'
}));

// Subscribe to system metrics
ws.send(JSON.stringify({
  type: 'subscribe',
  channel: 'metrics',
  filters: {
    metric_names: ['system.cpu.usage', 'system.memory.usage']
  }
}));
```

### Message Format

```javascript
// Incoming message
{
  "type": "agent.status.changed",
  "data": {
    "agent_id": "agent_123",
    "status": "running",
    "timestamp": "2024-01-15T10:30:00Z"
  },
  "channel": "agents.status"
}
```

## SDK Examples

### Python SDK

```python
from connect_by_snash import ConnectClient

# Initialize client
client = ConnectClient(
    base_url='http://localhost:8000/api/v1',
    api_key='your-api-key'
)

# List agents
agents = client.agents.list(status='active')

# Create workflow
workflow = client.workflows.create({
    'name': 'My Workflow',
    'description': 'Automated data processing',
    'steps': [
        {
            'name': 'Data Ingestion',
            'type': 'agent',
            'agent_id': 'agent_123'
        }
    ]
})

# Execute workflow
execution = client.workflows.execute(workflow.id)
```

### JavaScript SDK

```javascript
import { ConnectClient } from '@snash/connect-client';

// Initialize client
const client = new ConnectClient({
  baseUrl: 'http://localhost:8000/api/v1',
  apiKey: 'your-api-key'
});

// List agents
const agents = await client.agents.list({ status: 'active' });

// Create workflow
const workflow = await client.workflows.create({
  name: 'My Workflow',
  description: 'Automated data processing',
  steps: [
    {
      name: 'Data Ingestion',
      type: 'agent',
      agentId: 'agent_123'
    }
  ]
});

// Execute workflow
const execution = await client.workflows.execute(workflow.id);
```

## Pagination

All list endpoints support pagination:

```http
GET /api/v1/agents?page=2&limit=50
```

Response includes pagination metadata:

```json
{
  "data": {
    "items": [...],
    "pagination": {
      "page": 2,
      "limit": 50,
      "total": 150,
      "pages": 3,
      "has_next": true,
      "has_prev": true
    }
  }
}
```

## Filtering and Sorting

### Filtering

```http
GET /api/v1/agents?status=active&type=data_processor&created_after=2024-01-01
```

### Sorting

```http
GET /api/v1/agents?sort=created_at&order=desc
```

### Search

```http
GET /api/v1/agents?search=data processing
```

## Bulk Operations

### Bulk Create

```http
POST /api/v1/agents/bulk
```

```json
{
  "agents": [
    {
      "name": "Agent 1",
      "type": "processor"
    },
    {
      "name": "Agent 2",
      "type": "analyzer"
    }
  ]
}
```

### Bulk Update

```http
PUT /api/v1/agents/bulk
```

```json
{
  "updates": [
    {
      "id": "agent_123",
      "status": "inactive"
    },
    {
      "id": "agent_456",
      "config": {
        "timeout": 300
      }
    }
  ]
}
```

### Bulk Delete

```http
DELETE /api/v1/agents/bulk
```

```json
{
  "ids": ["agent_123", "agent_456", "agent_789"]
}
```

## Webhooks

Connect by Snash supports webhooks for real-time notifications:

### Webhook Configuration

```http
POST /api/v1/webhooks
```

```json
{
  "url": "https://your-app.com/webhooks/connect",
  "events": [
    "agent.status.changed",
    "workflow.execution.completed",
    "alert.triggered"
  ],
  "secret": "webhook-secret-key",
  "active": true
}
```

### Webhook Payload

```json
{
  "event": "workflow.execution.completed",
  "data": {
    "workflow_id": "workflow_123",
    "execution_id": "exec_456",
    "status": "success",
    "duration": 45.2,
    "timestamp": "2024-01-15T10:30:00Z"
  },
  "webhook_id": "webhook_789",
  "delivery_id": "delivery_012"
}
```

### Webhook Verification

```python
import hmac
import hashlib

def verify_webhook(payload, signature, secret):
    expected = hmac.new(
        secret.encode(),
        payload.encode(),
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(f"sha256={expected}", signature)
```

## API Versioning

Connect by Snash uses URL-based versioning:

- Current version: `/api/v1`
- Beta features: `/api/v2-beta`
- Legacy support: `/api/v0` (deprecated)

## Support

For API support and questions:

- **Documentation**: https://docs.snash.world/api
- **Support Email**: api-support@snash.world
- **Discord**: https://discord.gg/snash-world
- **GitHub Issues**: https://github.com/snash-world/connect-by-snash/issues

---

*Last updated: January 15, 2024*