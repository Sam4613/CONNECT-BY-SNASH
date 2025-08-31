# Connect by Snash API Specifications

## Overview

This document provides detailed technical specifications for the Connect by Snash RESTful API. The API follows OpenAPI 3.0 standards and implements enterprise-grade security, scalability, and reliability features.

## API Information

- **Version**: 1.0.0
- **Base URL**: `https://api.snash.world/v1`
- **Protocol**: HTTPS only
- **Content Type**: `application/json`
- **Character Encoding**: UTF-8

## OpenAPI Specification

```yaml
openapi: 3.0.3
info:
  title: Connect by Snash API
  description: Enterprise AI-powered automation and workflow orchestration platform
  version: 1.0.0
  contact:
    name: Snash API Support
    url: https://docs.snash.world
    email: api-support@snash.world
  license:
    name: Proprietary
    url: https://snash.world/license

servers:
  - url: https://api.snash.world/v1
    description: Production server
  - url: https://staging-api.snash.world/v1
    description: Staging server
  - url: https://dev-api.snash.world/v1
    description: Development server

security:
  - BearerAuth: []
  - ApiKeyAuth: []
  - OAuth2: []

components:
  securitySchemes:
    BearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
    ApiKeyAuth:
      type: apiKey
      in: header
      name: X-API-Key
    OAuth2:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://auth.snash.world/oauth/authorize
          tokenUrl: https://auth.snash.world/oauth/token
          scopes:
            read: Read access to resources
            write: Write access to resources
            admin: Administrative access
```

## Authentication

### JWT Bearer Token

```http
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

**Token Structure:**

```json
{
  "header": {
    "alg": "RS256",
    "typ": "JWT",
    "kid": "key-id-123"
  },
  "payload": {
    "sub": "user_123",
    "iss": "https://auth.snash.world",
    "aud": "https://api.snash.world",
    "exp": 1705123456,
    "iat": 1705037056,
    "scope": "read write",
    "roles": ["developer", "operator"]
  }
}
```

### API Key Authentication

```http
X-API-Key: snash_ak_1234567890abcdef
X-API-Secret: snash_as_fedcba0987654321
```

### OAuth 2.0 Flow

#### Authorization Code Flow

1. **Authorization Request**

```http
GET /oauth/authorize?response_type=code&client_id=CLIENT_ID&redirect_uri=REDIRECT_URI&scope=read+write&state=STATE
```

2. **Token Exchange**

```http
POST /oauth/token
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=AUTH_CODE&client_id=CLIENT_ID&client_secret=CLIENT_SECRET&redirect_uri=REDIRECT_URI
```

3. **Token Response**

```json
{
  "access_token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "Bearer",
  "expires_in": 3600,
  "refresh_token": "rt_1234567890abcdef",
  "scope": "read write"
}
```

## Rate Limiting

### Rate Limit Headers

```http
X-RateLimit-Limit: 1000
X-RateLimit-Remaining: 999
X-RateLimit-Reset: 1705123456
X-RateLimit-Window: 3600
```

### Rate Limit Tiers

| Tier | Requests/Hour | Burst Limit | Concurrent Requests |
|------|---------------|-------------|--------------------|
| Free | 1,000 | 100 | 10 |
| Pro | 10,000 | 500 | 50 |
| Enterprise | 100,000 | 2,000 | 200 |
| Custom | Unlimited | Custom | Custom |

### Rate Limit Exceeded Response

```json
{
  "error": {
    "code": "RATE_LIMIT_EXCEEDED",
    "message": "Rate limit exceeded. Try again in 3600 seconds.",
    "details": {
      "limit": 1000,
      "window": 3600,
      "reset_at": "2024-01-15T11:30:00Z"
    }
  }
}
```

## Request/Response Format

### Standard Request Headers

```http
Content-Type: application/json
Accept: application/json
User-Agent: MyApp/1.0.0
X-Request-ID: req_1234567890abcdef
X-Client-Version: 1.0.0
```

### Standard Response Headers

```http
Content-Type: application/json; charset=utf-8
X-Request-ID: req_1234567890abcdef
X-Response-Time: 123ms
X-API-Version: 1.0.0
Cache-Control: no-cache
```

### Success Response Format

```json
{
  "success": true,
  "data": {
    // Response data
  },
  "meta": {
    "request_id": "req_1234567890abcdef",
    "timestamp": "2024-01-15T10:30:00Z",
    "version": "1.0.0"
  }
}
```

### Error Response Format

```json
{
  "success": false,
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable error message",
    "details": {
      "field": "Specific field error",
      "validation_errors": [
        {
          "field": "email",
          "message": "Invalid email format",
          "code": "INVALID_FORMAT"
        }
      ]
    }
  },
  "meta": {
    "request_id": "req_1234567890abcdef",
    "timestamp": "2024-01-15T10:30:00Z",
    "version": "1.0.0"
  }
}
```

## Data Models

### Agent Model

```json
{
  "id": "agent_123",
  "name": "Data Processor",
  "description": "Processes and analyzes data from multiple sources",
  "type": "custom",
  "status": "active",
  "configuration": {
    "model": "gpt-4",
    "temperature": 0.7,
    "max_tokens": 2000,
    "tools": ["web_search", "calculator", "file_processor"]
  },
  "capabilities": [
    "text_processing",
    "data_analysis",
    "report_generation"
  ],
  "metadata": {
    "created_by": "user_123",
    "created_at": "2024-01-15T10:30:00Z",
    "updated_at": "2024-01-15T10:30:00Z",
    "version": "1.0.0",
    "tags": ["data", "analysis", "automation"]
  },
  "performance": {
    "total_executions": 1500,
    "success_rate": 0.98,
    "average_response_time": 2.5,
    "last_execution": "2024-01-15T10:25:00Z"
  }
}
```

### Workflow Model

```json
{
  "id": "workflow_456",
  "name": "Customer Onboarding",
  "description": "Automated customer onboarding process",
  "status": "active",
  "trigger": {
    "type": "webhook",
    "configuration": {
      "url": "/webhooks/customer-signup",
      "method": "POST",
      "authentication": "api_key"
    }
  },
  "steps": [
    {
      "id": "step_1",
      "name": "Validate Customer Data",
      "type": "agent_execution",
      "agent_id": "agent_123",
      "configuration": {
        "input_mapping": {
          "customer_data": "$.trigger.payload"
        },
        "output_mapping": {
          "validation_result": "$.result.valid",
          "errors": "$.result.errors"
        }
      },
      "retry_policy": {
        "max_attempts": 3,
        "backoff_strategy": "exponential",
        "initial_delay": 1000
      }
    },
    {
      "id": "step_2",
      "name": "Send Welcome Email",
      "type": "integration_call",
      "integration_id": "email_service",
      "configuration": {
        "template": "welcome_email",
        "recipient": "$.trigger.payload.email",
        "variables": {
          "customer_name": "$.trigger.payload.name"
        }
      },
      "condition": {
        "expression": "$.step_1.validation_result == true"
      }
    }
  ],
  "metadata": {
    "created_by": "user_123",
    "created_at": "2024-01-15T10:30:00Z",
    "updated_at": "2024-01-15T10:30:00Z",
    "version": "1.2.0",
    "tags": ["onboarding", "automation", "customer"]
  },
  "performance": {
    "total_executions": 500,
    "success_rate": 0.95,
    "average_duration": 45.2,
    "last_execution": "2024-01-15T10:20:00Z"
  }
}
```

### Execution Model

```json
{
  "id": "exec_789",
  "workflow_id": "workflow_456",
  "status": "completed",
  "trigger_data": {
    "type": "webhook",
    "payload": {
      "customer_id": "cust_123",
      "email": "customer@example.com",
      "name": "John Doe"
    },
    "timestamp": "2024-01-15T10:15:00Z"
  },
  "steps": [
    {
      "id": "step_1",
      "status": "completed",
      "started_at": "2024-01-15T10:15:01Z",
      "completed_at": "2024-01-15T10:15:05Z",
      "duration": 4.2,
      "input": {
        "customer_data": {
          "customer_id": "cust_123",
          "email": "customer@example.com",
          "name": "John Doe"
        }
      },
      "output": {
        "validation_result": true,
        "errors": []
      },
      "logs": [
        {
          "level": "info",
          "message": "Starting customer data validation",
          "timestamp": "2024-01-15T10:15:01Z"
        },
        {
          "level": "info",
          "message": "Validation completed successfully",
          "timestamp": "2024-01-15T10:15:05Z"
        }
      ]
    }
  ],
  "metadata": {
    "started_at": "2024-01-15T10:15:00Z",
    "completed_at": "2024-01-15T10:15:45Z",
    "duration": 45.2,
    "triggered_by": "webhook",
    "execution_context": {
      "user_id": "user_123",
      "environment": "production",
      "region": "us-east-1"
    }
  }
}
```

## API Endpoints

### Authentication Endpoints

#### POST /auth/login

Authenticate user and obtain access token.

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
    "access_token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
    "refresh_token": "rt_1234567890abcdef",
    "token_type": "Bearer",
    "expires_in": 3600,
    "user": {
      "id": "user_123",
      "email": "user@example.com",
      "name": "John Doe",
      "roles": ["developer"]
    }
  }
}
```

#### POST /auth/refresh

Refresh access token using refresh token.

**Request:**

```json
{
  "refresh_token": "rt_1234567890abcdef"
}
```

**Response:**

```json
{
  "success": true,
  "data": {
    "access_token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
    "token_type": "Bearer",
    "expires_in": 3600
  }
}
```

#### POST /auth/logout

Invalidate current session and tokens.

**Request:**

```json
{
  "refresh_token": "rt_1234567890abcdef"
}
```

**Response:**

```json
{
  "success": true,
  "data": {
    "message": "Successfully logged out"
  }
}
```

### Agent Management

#### GET /agents

Retrieve list of agents with filtering and pagination.

**Query Parameters:**

- `page` (integer): Page number (default: 1)
- `limit` (integer): Items per page (default: 20, max: 100)
- `status` (string): Filter by status (active, inactive, error)
- `type` (string): Filter by agent type
- `search` (string): Search in name and description
- `sort` (string): Sort field (name, created_at, updated_at)
- `order` (string): Sort order (asc, desc)

**Response:**

```json
{
  "success": true,
  "data": {
    "agents": [
      {
        "id": "agent_123",
        "name": "Data Processor",
        "type": "custom",
        "status": "active",
        "created_at": "2024-01-15T10:30:00Z"
      }
    ],
    "pagination": {
      "page": 1,
      "limit": 20,
      "total": 150,
      "pages": 8,
      "has_next": true,
      "has_prev": false
    }
  }
}
```

#### GET /agents/{agent_id}

Retrieve specific agent details.

**Path Parameters:**

- `agent_id` (string): Agent identifier

**Response:**

```json
{
  "success": true,
  "data": {
    "agent": {
      // Full agent model as shown above
    }
  }
}
```

#### POST /agents

Create new agent.

**Request:**

```json
{
  "name": "Data Processor",
  "description": "Processes and analyzes data from multiple sources",
  "type": "custom",
  "configuration": {
    "model": "gpt-4",
    "temperature": 0.7,
    "max_tokens": 2000,
    "tools": ["web_search", "calculator"]
  },
  "capabilities": [
    "text_processing",
    "data_analysis"
  ],
  "tags": ["data", "analysis"]
}
```

**Response:**

```json
{
  "success": true,
  "data": {
    "agent": {
      "id": "agent_123",
      // Full agent model
    }
  }
}
```

#### PUT /agents/{agent_id}

Update existing agent.

**Path Parameters:**

- `agent_id` (string): Agent identifier

**Request:**

```json
{
  "name": "Updated Data Processor",
  "description": "Enhanced data processing capabilities",
  "configuration": {
    "temperature": 0.8
  }
}
```

**Response:**

```json
{
  "success": true,
  "data": {
    "agent": {
      // Updated agent model
    }
  }
}
```

#### DELETE /agents/{agent_id}

Delete agent.

**Path Parameters:**

- `agent_id` (string): Agent identifier

**Response:**

```json
{
  "success": true,
  "data": {
    "message": "Agent deleted successfully"
  }
}
```

#### POST /agents/{agent_id}/execute

Execute agent with input data.

**Path Parameters:**

- `agent_id` (string): Agent identifier

**Request:**

```json
{
  "input": {
    "text": "Analyze this data and provide insights",
    "data": {
      "sales": [100, 150, 200, 175, 225]
    }
  },
  "configuration": {
    "temperature": 0.5
  },
  "context": {
    "user_id": "user_123",
    "session_id": "session_456"
  }
}
```

**Response:**

```json
{
  "success": true,
  "data": {
    "execution_id": "exec_789",
    "result": {
      "output": "Based on the sales data analysis...",
      "insights": [
        "Sales show an upward trend",
        "Average growth rate is 15%"
      ],
      "confidence": 0.92
    },
    "metadata": {
      "execution_time": 2.5,
      "tokens_used": 150,
      "model_version": "gpt-4-0613"
    }
  }
}
```

### Workflow Management

#### GET /workflows

Retrieve list of workflows.

**Query Parameters:**

- `page` (integer): Page number
- `limit` (integer): Items per page
- `status` (string): Filter by status
- `search` (string): Search in name and description
- `sort` (string): Sort field
- `order` (string): Sort order

**Response:**

```json
{
  "success": true,
  "data": {
    "workflows": [
      {
        "id": "workflow_456",
        "name": "Customer Onboarding",
        "status": "active",
        "created_at": "2024-01-15T10:30:00Z",
        "performance": {
          "total_executions": 500,
          "success_rate": 0.95
        }
      }
    ],
    "pagination": {
      "page": 1,
      "limit": 20,
      "total": 75,
      "pages": 4
    }
  }
}
```

#### GET /workflows/{workflow_id}

Retrieve specific workflow details.

**Response:**

```json
{
  "success": true,
  "data": {
    "workflow": {
      // Full workflow model
    }
  }
}
```

#### POST /workflows

Create new workflow.

**Request:**

```json
{
  "name": "Customer Onboarding",
  "description": "Automated customer onboarding process",
  "trigger": {
    "type": "webhook",
    "configuration": {
      "url": "/webhooks/customer-signup",
      "method": "POST"
    }
  },
  "steps": [
    {
      "name": "Validate Customer Data",
      "type": "agent_execution",
      "agent_id": "agent_123",
      "configuration": {
        "input_mapping": {
          "customer_data": "$.trigger.payload"
        }
      }
    }
  ]
}
```

#### POST /workflows/{workflow_id}/execute

Manually execute workflow.

**Request:**

```json
{
  "input": {
    "customer_id": "cust_123",
    "email": "customer@example.com"
  },
  "context": {
    "user_id": "user_123"
  }
}
```

**Response:**

```json
{
  "success": true,
  "data": {
    "execution_id": "exec_789",
    "status": "running",
    "started_at": "2024-01-15T10:30:00Z"
  }
}
```

### Execution Monitoring

#### GET /executions

Retrieve list of workflow executions.

**Query Parameters:**

- `workflow_id` (string): Filter by workflow
- `status` (string): Filter by status
- `start_date` (string): Filter by start date (ISO 8601)
- `end_date` (string): Filter by end date (ISO 8601)

**Response:**

```json
{
  "success": true,
  "data": {
    "executions": [
      {
        "id": "exec_789",
        "workflow_id": "workflow_456",
        "status": "completed",
        "started_at": "2024-01-15T10:15:00Z",
        "completed_at": "2024-01-15T10:15:45Z",
        "duration": 45.2
      }
    ]
  }
}
```

#### GET /executions/{execution_id}

Retrieve specific execution details.

**Response:**

```json
{
  "success": true,
  "data": {
    "execution": {
      // Full execution model
    }
  }
}
```

#### POST /executions/{execution_id}/cancel

Cancel running execution.

**Response:**

```json
{
  "success": true,
  "data": {
    "message": "Execution cancelled successfully",
    "execution_id": "exec_789",
    "status": "cancelled"
  }
}
```

### Integration Management

#### GET /integrations

Retrieve list of available integrations.

**Response:**

```json
{
  "success": true,
  "data": {
    "integrations": [
      {
        "id": "slack_integration",
        "name": "Slack",
        "type": "communication",
        "status": "active",
        "capabilities": [
          "send_message",
          "create_channel",
          "invite_user"
        ]
      }
    ]
  }
}
```

#### POST /integrations/{integration_id}/configure

Configure integration settings.

**Request:**

```json
{
  "configuration": {
    "api_key": "slack_api_key_123",
    "workspace_url": "https://mycompany.slack.com",
    "default_channel": "#general"
  },
  "enabled": true
}
```

### Monitoring & Analytics

#### GET /monitoring/metrics

Retrieve system metrics.

**Query Parameters:**

- `metric_type` (string): Type of metric (cpu, memory, requests)
- `start_time` (string): Start time (ISO 8601)
- `end_time` (string): End time (ISO 8601)
- `granularity` (string): Data granularity (1m, 5m, 1h, 1d)

**Response:**

```json
{
  "success": true,
  "data": {
    "metrics": [
      {
        "timestamp": "2024-01-15T10:30:00Z",
        "cpu_usage": 45.2,
        "memory_usage": 67.8,
        "active_requests": 125
      }
    ],
    "summary": {
      "avg_cpu": 42.5,
      "max_memory": 78.9,
      "total_requests": 15000
    }
  }
}
```

#### GET /monitoring/health

Retrieve system health status.

**Response:**

```json
{
  "success": true,
  "data": {
    "status": "healthy",
    "timestamp": "2024-01-15T10:30:00Z",
    "components": {
      "api": {
        "status": "healthy",
        "response_time": 45
      },
      "database": {
        "status": "healthy",
        "connection_pool": 8
      },
      "cache": {
        "status": "healthy",
        "hit_rate": 0.95
      }
    }
  }
}
```

## WebSocket API

### Connection

```javascript
const ws = new WebSocket('wss://api.snash.world/v1/ws');

// Authentication
ws.send(JSON.stringify({
  type: 'auth',
  token: 'your_jwt_token'
}));
```

### Real-time Events

#### Workflow Execution Updates

```json
{
  "type": "execution_update",
  "data": {
    "execution_id": "exec_789",
    "workflow_id": "workflow_456",
    "status": "running",
    "current_step": "step_2",
    "progress": 0.6,
    "timestamp": "2024-01-15T10:30:00Z"
  }
}
```

#### Agent Status Changes

```json
{
  "type": "agent_status",
  "data": {
    "agent_id": "agent_123",
    "status": "active",
    "timestamp": "2024-01-15T10:30:00Z"
  }
}
```

#### System Alerts

```json
{
  "type": "system_alert",
  "data": {
    "severity": "warning",
    "message": "High CPU usage detected",
    "component": "api_server",
    "timestamp": "2024-01-15T10:30:00Z"
  }
}
```

## Error Codes

### Authentication Errors (4000-4099)

| Code | Message | Description |
|------|---------|-------------|
| 4001 | INVALID_CREDENTIALS | Invalid email or password |
| 4002 | TOKEN_EXPIRED | JWT token has expired |
| 4003 | TOKEN_INVALID | JWT token is malformed or invalid |
| 4004 | MFA_REQUIRED | Multi-factor authentication required |
| 4005 | MFA_INVALID | Invalid MFA code |
| 4006 | ACCOUNT_LOCKED | Account temporarily locked |
| 4007 | INSUFFICIENT_PERMISSIONS | User lacks required permissions |

### Validation Errors (4100-4199)

| Code | Message | Description |
|------|---------|-------------|
| 4101 | VALIDATION_ERROR | Request validation failed |
| 4102 | REQUIRED_FIELD_MISSING | Required field is missing |
| 4103 | INVALID_FORMAT | Field format is invalid |
| 4104 | VALUE_OUT_OF_RANGE | Field value is out of allowed range |
| 4105 | DUPLICATE_VALUE | Value already exists |

### Resource Errors (4200-4299)

| Code | Message | Description |
|------|---------|-------------|
| 4201 | RESOURCE_NOT_FOUND | Requested resource not found |
| 4202 | RESOURCE_CONFLICT | Resource conflict detected |
| 4203 | RESOURCE_LOCKED | Resource is currently locked |
| 4204 | RESOURCE_QUOTA_EXCEEDED | Resource quota exceeded |

### System Errors (5000-5099)

| Code | Message | Description |
|------|---------|-------------|
| 5001 | INTERNAL_SERVER_ERROR | Internal server error occurred |
| 5002 | SERVICE_UNAVAILABLE | Service temporarily unavailable |
| 5003 | DATABASE_ERROR | Database operation failed |
| 5004 | EXTERNAL_SERVICE_ERROR | External service error |
| 5005 | TIMEOUT_ERROR | Request timeout |

## SDK Examples

### Python SDK

```python
from connect_by_snash import SnashClient

# Initialize client
client = SnashClient(
    api_key="your_api_key",
    base_url="https://api.snash.world/v1"
)

# Create agent
agent = client.agents.create({
    "name": "Data Processor",
    "type": "custom",
    "configuration": {
        "model": "gpt-4",
        "temperature": 0.7
    }
})

# Execute agent
result = client.agents.execute(agent.id, {
    "input": {
        "text": "Analyze this data"
    }
})

# Create workflow
workflow = client.workflows.create({
    "name": "Data Processing Pipeline",
    "steps": [
        {
            "name": "Process Data",
            "type": "agent_execution",
            "agent_id": agent.id
        }
    ]
})

# Execute workflow
execution = client.workflows.execute(workflow.id, {
    "input": {"data": "sample data"}
})

# Monitor execution
status = client.executions.get(execution.id)
print(f"Execution status: {status.status}")
```

### JavaScript SDK

```javascript
import { SnashClient } from '@snash/connect-sdk';

// Initialize client
const client = new SnashClient({
  apiKey: 'your_api_key',
  baseUrl: 'https://api.snash.world/v1'
});

// Create agent
const agent = await client.agents.create({
  name: 'Data Processor',
  type: 'custom',
  configuration: {
    model: 'gpt-4',
    temperature: 0.7
  }
});

// Execute agent
const result = await client.agents.execute(agent.id, {
  input: {
    text: 'Analyze this data'
  }
});

// Create workflow
const workflow = await client.workflows.create({
  name: 'Data Processing Pipeline',
  steps: [
    {
      name: 'Process Data',
      type: 'agent_execution',
      agent_id: agent.id
    }
  ]
});

// Execute workflow with real-time updates
const execution = await client.workflows.execute(workflow.id, {
  input: { data: 'sample data' }
});

// Subscribe to execution updates
client.ws.subscribe('execution_update', (event) => {
  if (event.data.execution_id === execution.id) {
    console.log(`Execution progress: ${event.data.progress * 100}%`);
  }
});
```

## Pagination

### Request Parameters

- `page`: Page number (1-based, default: 1)
- `limit`: Items per page (default: 20, max: 100)
- `sort`: Sort field
- `order`: Sort order (asc/desc)

### Response Format

```json
{
  "data": {
    "items": [...],
    "pagination": {
      "page": 1,
      "limit": 20,
      "total": 150,
      "pages": 8,
      "has_next": true,
      "has_prev": false,
      "next_page": 2,
      "prev_page": null
    }
  }
}
```

### Cursor-based Pagination

For large datasets, use cursor-based pagination:

```json
{
  "data": {
    "items": [...],
    "pagination": {
      "cursor": "eyJpZCI6MTIzLCJjcmVhdGVkX2F0IjoiMjAyNC0wMS0xNVQxMDozMDowMFoifQ==",
      "has_more": true,
      "limit": 20
    }
  }
}
```

## Filtering and Search

### Query Parameters

- `search`: Full-text search
- `filter[field]`: Filter by field value
- `filter[field][operator]`: Filter with operator

### Supported Operators

- `eq`: Equal
- `ne`: Not equal
- `gt`: Greater than
- `gte`: Greater than or equal
- `lt`: Less than
- `lte`: Less than or equal
- `in`: In array
- `nin`: Not in array
- `contains`: Contains substring
- `starts_with`: Starts with
- `ends_with`: Ends with

### Example

```
GET /agents?search=data&filter[status]=active&filter[created_at][gte]=2024-01-01&sort=name&order=asc
```

## Bulk Operations

### Bulk Create

```json
POST /agents/bulk
{
  "agents": [
    {
      "name": "Agent 1",
      "type": "custom"
    },
    {
      "name": "Agent 2",
      "type": "custom"
    }
  ]
}
```

### Bulk Update

```json
PUT /agents/bulk
{
  "updates": [
    {
      "id": "agent_123",
      "data": {
        "status": "inactive"
      }
    },
    {
      "id": "agent_456",
      "data": {
        "status": "inactive"
      }
    }
  ]
}
```

### Bulk Delete

```json
DELETE /agents/bulk
{
  "ids": ["agent_123", "agent_456", "agent_789"]
}
```

## Webhooks

### Webhook Configuration

```json
POST /webhooks
{
  "url": "https://your-app.com/webhooks/snash",
  "events": [
    "workflow.execution.completed",
    "workflow.execution.failed",
    "agent.status.changed"
  ],
  "secret": "your_webhook_secret",
  "active": true
}
```

### Webhook Payload

```json
{
  "id": "evt_123456",
  "type": "workflow.execution.completed",
  "data": {
    "execution_id": "exec_789",
    "workflow_id": "workflow_456",
    "status": "completed",
    "result": {
      // Execution result data
    }
  },
  "timestamp": "2024-01-15T10:30:00Z",
  "api_version": "1.0.0"
}
```

### Webhook Verification

```python
import hmac
import hashlib

def verify_webhook(payload, signature, secret):
    expected_signature = hmac.new(
        secret.encode('utf-8'),
        payload.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(
        f"sha256={expected_signature}",
        signature
    )
```

## API Versioning

### Version Header

```http
Accept: application/vnd.snash.v1+json
```

### URL Versioning

```
https://api.snash.world/v1/agents
https://api.snash.world/v2/agents
```

### Deprecation Notice

```http
Deprecation: true
Sunset: Wed, 15 Jan 2025 10:30:00 GMT
Link: <https://api.snash.world/v2/agents>; rel="successor-version"
```

## Support

### API Support

- **Documentation**: https://docs.snash.world
- **API Status**: https://status.snash.world
- **Support Email**: api-support@snash.world
- **Developer Forum**: https://community.snash.world

### Rate Limit Support

If you need higher rate limits, contact our sales team at sales@snash.world.

---

**Last Updated**: January 15, 2024  
**API Version**: 1.0.0  
**Document Version**: 1.0.0