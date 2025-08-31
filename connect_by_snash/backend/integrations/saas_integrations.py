"""Enterprise SaaS Integration Templates for Connect by Snash

Provides pre-configured integration templates for popular SaaS platforms
including CRM, ERP, communication, productivity, and marketing tools.
"""

import json
import logging
from typing import Dict, List, Any, Optional, Union
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import asyncio
import aiohttp
import requests
from urllib.parse import urlencode, urlparse
import base64
import hashlib
import hmac

from ..services.integration_service import (
    IntegrationType, AuthType, IntegrationConfig, AuthConfig,
    IntegrationRequest, IntegrationResponse, SyncDirection
)
from ..utils.security import SecurityManager
from ..utils.validation import ValidationUtils

logger = logging.getLogger(__name__)

class SaaSPlatform(Enum):
    """Supported SaaS platforms"""
    SALESFORCE = "salesforce"
    HUBSPOT = "hubspot"
    SLACK = "slack"
    MICROSOFT_365 = "microsoft_365"
    GOOGLE_WORKSPACE = "google_workspace"
    ZENDESK = "zendesk"
    JIRA = "jira"
    CONFLUENCE = "confluence"
    TRELLO = "trello"
    ASANA = "asana"
    MONDAY = "monday"
    NOTION = "notion"
    AIRTABLE = "airtable"
    SHOPIFY = "shopify"
    STRIPE = "stripe"
    PAYPAL = "paypal"
    MAILCHIMP = "mailchimp"
    SENDGRID = "sendgrid"
    TWILIO = "twilio"
    ZOOM = "zoom"
    DROPBOX = "dropbox"
    BOX = "box"
    GITHUB = "github"
    GITLAB = "gitlab"
    BITBUCKET = "bitbucket"

@dataclass
class SaaSConnectionConfig:
    """SaaS connection configuration"""
    platform: SaaSPlatform
    base_url: str
    api_version: str = "v1"
    timeout: int = 30
    rate_limit: int = 100  # requests per minute
    retry_attempts: int = 3
    retry_delay: int = 1
    additional_headers: Dict[str, str] = None
    webhook_secret: Optional[str] = None

@dataclass
class APIEndpoint:
    """API endpoint configuration"""
    path: str
    method: str = "GET"
    description: str = ""
    parameters: Dict[str, Any] = None
    required_scopes: List[str] = None
    rate_limit: Optional[int] = None

class SaaSIntegrationTemplate:
    """Base class for SaaS integration templates"""
    
    def __init__(self, platform: SaaSPlatform):
        self.platform = platform
        self.security_manager = SecurityManager()
        self.validator = ValidationUtils()
    
    def get_template_config(self) -> Dict[str, Any]:
        """Get integration template configuration"""
        return {
            'name': f'{self.platform.value.replace("_", " ").title()} Integration',
            'description': f'Connect to {self.platform.value.replace("_", " ").title()}',
            'integration_type': IntegrationType.CRM,
            'auth_types': self._get_supported_auth_types(),
            'configuration_schema': self._get_configuration_schema(),
            'endpoints': self._get_endpoints(),
            'webhooks': self._get_webhook_config(),
            'scopes': self._get_required_scopes(),
            'examples': self._get_examples()
        }
    
    def _get_supported_auth_types(self) -> List[AuthType]:
        """Get supported authentication types"""
        # Most SaaS platforms support OAuth2
        return [AuthType.OAUTH2, AuthType.API_KEY]
    
    def _get_configuration_schema(self) -> Dict[str, Any]:
        """Get configuration schema"""
        return {
            'type': 'object',
            'properties': {
                'base_url': {
                    'type': 'string',
                    'description': 'API base URL',
                    'default': self._get_default_base_url()
                },
                'api_version': {
                    'type': 'string',
                    'description': 'API version',
                    'default': 'v1'
                },
                'timeout': {
                    'type': 'integer',
                    'description': 'Request timeout in seconds',
                    'default': 30
                },
                'rate_limit': {
                    'type': 'integer',
                    'description': 'Rate limit (requests per minute)',
                    'default': 100
                }
            },
            'required': ['base_url']
        }
    
    def _get_default_base_url(self) -> str:
        """Get default base URL for the platform"""
        urls = {
            SaaSPlatform.SALESFORCE: "https://your-instance.salesforce.com",
            SaaSPlatform.HUBSPOT: "https://api.hubapi.com",
            SaaSPlatform.SLACK: "https://slack.com/api",
            SaaSPlatform.MICROSOFT_365: "https://graph.microsoft.com",
            SaaSPlatform.GOOGLE_WORKSPACE: "https://www.googleapis.com",
            SaaSPlatform.ZENDESK: "https://your-domain.zendesk.com/api",
            SaaSPlatform.JIRA: "https://your-domain.atlassian.net",
            SaaSPlatform.GITHUB: "https://api.github.com",
            SaaSPlatform.STRIPE: "https://api.stripe.com",
            SaaSPlatform.SHOPIFY: "https://your-shop.myshopify.com/admin/api"
        }
        return urls.get(self.platform, "https://api.example.com")
    
    def _get_endpoints(self) -> List[Dict[str, Any]]:
        """Get available API endpoints"""
        return []
    
    def _get_webhook_config(self) -> Dict[str, Any]:
        """Get webhook configuration"""
        return {
            'supported': False,
            'events': [],
            'verification_method': 'signature'
        }
    
    def _get_required_scopes(self) -> List[str]:
        """Get required OAuth scopes"""
        return []
    
    def _get_examples(self) -> List[Dict[str, Any]]:
        """Get usage examples"""
        return []

class SalesforceIntegration(SaaSIntegrationTemplate):
    """Salesforce CRM integration"""
    
    def __init__(self):
        super().__init__(SaaSPlatform.SALESFORCE)
    
    def _get_endpoints(self) -> List[Dict[str, Any]]:
        """Get Salesforce API endpoints"""
        return [
            {
                'name': 'accounts',
                'path': '/services/data/v58.0/sobjects/Account',
                'method': 'GET',
                'description': 'Get accounts',
                'parameters': {'limit': 'integer', 'offset': 'integer'}
            },
            {
                'name': 'contacts',
                'path': '/services/data/v58.0/sobjects/Contact',
                'method': 'GET',
                'description': 'Get contacts',
                'parameters': {'limit': 'integer', 'offset': 'integer'}
            },
            {
                'name': 'opportunities',
                'path': '/services/data/v58.0/sobjects/Opportunity',
                'method': 'GET',
                'description': 'Get opportunities',
                'parameters': {'limit': 'integer', 'offset': 'integer'}
            },
            {
                'name': 'leads',
                'path': '/services/data/v58.0/sobjects/Lead',
                'method': 'GET',
                'description': 'Get leads',
                'parameters': {'limit': 'integer', 'offset': 'integer'}
            },
            {
                'name': 'query',
                'path': '/services/data/v58.0/query',
                'method': 'GET',
                'description': 'Execute SOQL query',
                'parameters': {'q': 'string'}
            }
        ]
    
    def _get_webhook_config(self) -> Dict[str, Any]:
        """Get Salesforce webhook configuration"""
        return {
            'supported': True,
            'events': [
                'account.created', 'account.updated', 'account.deleted',
                'contact.created', 'contact.updated', 'contact.deleted',
                'opportunity.created', 'opportunity.updated', 'opportunity.deleted',
                'lead.created', 'lead.updated', 'lead.deleted'
            ],
            'verification_method': 'certificate'
        }
    
    def _get_required_scopes(self) -> List[str]:
        """Get required Salesforce scopes"""
        return [
            'api', 'refresh_token', 'offline_access',
            'custom_permissions', 'full'
        ]
    
    def _get_examples(self) -> List[Dict[str, Any]]:
        """Get Salesforce usage examples"""
        return [
            {
                'name': 'Get All Accounts',
                'description': 'Retrieve all accounts from Salesforce',
                'request': {
                    'endpoint': 'accounts',
                    'method': 'GET',
                    'parameters': {'limit': 100}
                }
            },
            {
                'name': 'SOQL Query',
                'description': 'Execute custom SOQL query',
                'request': {
                    'endpoint': 'query',
                    'method': 'GET',
                    'parameters': {
                        'q': 'SELECT Id, Name, Email FROM Contact WHERE CreatedDate = TODAY'
                    }
                }
            }
        ]

class HubSpotIntegration(SaaSIntegrationTemplate):
    """HubSpot CRM integration"""
    
    def __init__(self):
        super().__init__(SaaSPlatform.HUBSPOT)
    
    def _get_endpoints(self) -> List[Dict[str, Any]]:
        """Get HubSpot API endpoints"""
        return [
            {
                'name': 'contacts',
                'path': '/crm/v3/objects/contacts',
                'method': 'GET',
                'description': 'Get contacts',
                'parameters': {'limit': 'integer', 'after': 'string'}
            },
            {
                'name': 'companies',
                'path': '/crm/v3/objects/companies',
                'method': 'GET',
                'description': 'Get companies',
                'parameters': {'limit': 'integer', 'after': 'string'}
            },
            {
                'name': 'deals',
                'path': '/crm/v3/objects/deals',
                'method': 'GET',
                'description': 'Get deals',
                'parameters': {'limit': 'integer', 'after': 'string'}
            },
            {
                'name': 'tickets',
                'path': '/crm/v3/objects/tickets',
                'method': 'GET',
                'description': 'Get tickets',
                'parameters': {'limit': 'integer', 'after': 'string'}
            }
        ]
    
    def _get_webhook_config(self) -> Dict[str, Any]:
        """Get HubSpot webhook configuration"""
        return {
            'supported': True,
            'events': [
                'contact.creation', 'contact.deletion', 'contact.propertyChange',
                'company.creation', 'company.deletion', 'company.propertyChange',
                'deal.creation', 'deal.deletion', 'deal.propertyChange'
            ],
            'verification_method': 'signature'
        }
    
    def _get_required_scopes(self) -> List[str]:
        """Get required HubSpot scopes"""
        return [
            'crm.objects.contacts.read', 'crm.objects.contacts.write',
            'crm.objects.companies.read', 'crm.objects.companies.write',
            'crm.objects.deals.read', 'crm.objects.deals.write'
        ]

class SlackIntegration(SaaSIntegrationTemplate):
    """Slack communication integration"""
    
    def __init__(self):
        super().__init__(SaaSPlatform.SLACK)
    
    def _get_endpoints(self) -> List[Dict[str, Any]]:
        """Get Slack API endpoints"""
        return [
            {
                'name': 'channels',
                'path': '/conversations.list',
                'method': 'GET',
                'description': 'List channels',
                'parameters': {'types': 'string', 'limit': 'integer'}
            },
            {
                'name': 'users',
                'path': '/users.list',
                'method': 'GET',
                'description': 'List users',
                'parameters': {'limit': 'integer'}
            },
            {
                'name': 'messages',
                'path': '/conversations.history',
                'method': 'GET',
                'description': 'Get channel messages',
                'parameters': {'channel': 'string', 'limit': 'integer'}
            },
            {
                'name': 'send_message',
                'path': '/chat.postMessage',
                'method': 'POST',
                'description': 'Send message',
                'parameters': {'channel': 'string', 'text': 'string'}
            }
        ]
    
    def _get_webhook_config(self) -> Dict[str, Any]:
        """Get Slack webhook configuration"""
        return {
            'supported': True,
            'events': [
                'message.channels', 'message.groups', 'message.im',
                'channel_created', 'channel_deleted', 'channel_rename',
                'user_change', 'team_join'
            ],
            'verification_method': 'signature'
        }
    
    def _get_required_scopes(self) -> List[str]:
        """Get required Slack scopes"""
        return [
            'channels:read', 'channels:history', 'chat:write',
            'users:read', 'groups:read', 'im:read'
        ]

class GitHubIntegration(SaaSIntegrationTemplate):
    """GitHub repository integration"""
    
    def __init__(self):
        super().__init__(SaaSPlatform.GITHUB)
    
    def _get_endpoints(self) -> List[Dict[str, Any]]:
        """Get GitHub API endpoints"""
        return [
            {
                'name': 'repositories',
                'path': '/user/repos',
                'method': 'GET',
                'description': 'List user repositories',
                'parameters': {'type': 'string', 'sort': 'string'}
            },
            {
                'name': 'issues',
                'path': '/repos/{owner}/{repo}/issues',
                'method': 'GET',
                'description': 'List repository issues',
                'parameters': {'state': 'string', 'labels': 'string'}
            },
            {
                'name': 'pull_requests',
                'path': '/repos/{owner}/{repo}/pulls',
                'method': 'GET',
                'description': 'List pull requests',
                'parameters': {'state': 'string', 'sort': 'string'}
            },
            {
                'name': 'commits',
                'path': '/repos/{owner}/{repo}/commits',
                'method': 'GET',
                'description': 'List commits',
                'parameters': {'since': 'string', 'until': 'string'}
            }
        ]
    
    def _get_webhook_config(self) -> Dict[str, Any]:
        """Get GitHub webhook configuration"""
        return {
            'supported': True,
            'events': [
                'push', 'pull_request', 'issues', 'issue_comment',
                'create', 'delete', 'release', 'star', 'watch'
            ],
            'verification_method': 'signature'
        }
    
    def _get_required_scopes(self) -> List[str]:
        """Get required GitHub scopes"""
        return [
            'repo', 'user', 'admin:repo_hook',
            'read:org', 'write:repo_hook'
        ]

class StripeIntegration(SaaSIntegrationTemplate):
    """Stripe payment integration"""
    
    def __init__(self):
        super().__init__(SaaSPlatform.STRIPE)
    
    def _get_supported_auth_types(self) -> List[AuthType]:
        """Stripe uses API keys"""
        return [AuthType.API_KEY]
    
    def _get_endpoints(self) -> List[Dict[str, Any]]:
        """Get Stripe API endpoints"""
        return [
            {
                'name': 'customers',
                'path': '/v1/customers',
                'method': 'GET',
                'description': 'List customers',
                'parameters': {'limit': 'integer', 'starting_after': 'string'}
            },
            {
                'name': 'charges',
                'path': '/v1/charges',
                'method': 'GET',
                'description': 'List charges',
                'parameters': {'limit': 'integer', 'created': 'object'}
            },
            {
                'name': 'subscriptions',
                'path': '/v1/subscriptions',
                'method': 'GET',
                'description': 'List subscriptions',
                'parameters': {'status': 'string', 'limit': 'integer'}
            },
            {
                'name': 'invoices',
                'path': '/v1/invoices',
                'method': 'GET',
                'description': 'List invoices',
                'parameters': {'status': 'string', 'limit': 'integer'}
            }
        ]
    
    def _get_webhook_config(self) -> Dict[str, Any]:
        """Get Stripe webhook configuration"""
        return {
            'supported': True,
            'events': [
                'charge.succeeded', 'charge.failed', 'charge.dispute.created',
                'customer.created', 'customer.updated', 'customer.deleted',
                'invoice.payment_succeeded', 'invoice.payment_failed',
                'subscription.created', 'subscription.updated', 'subscription.deleted'
            ],
            'verification_method': 'signature'
        }

class SaaSIntegrationFactory:
    """Factory for creating SaaS integrations"""
    
    _integrations = {
        SaaSPlatform.SALESFORCE: SalesforceIntegration,
        SaaSPlatform.HUBSPOT: HubSpotIntegration,
        SaaSPlatform.SLACK: SlackIntegration,
        SaaSPlatform.GITHUB: GitHubIntegration,
        SaaSPlatform.STRIPE: StripeIntegration,
        # Add more SaaS integrations here
    }
    
    @classmethod
    def create_integration(cls, platform: SaaSPlatform) -> SaaSIntegrationTemplate:
        """Create SaaS integration instance"""
        integration_class = cls._integrations.get(platform)
        if not integration_class:
            raise ValueError(f"Unsupported SaaS platform: {platform}")
        
        return integration_class()
    
    @classmethod
    def get_supported_platforms(cls) -> List[SaaSPlatform]:
        """Get list of supported SaaS platforms"""
        return list(cls._integrations.keys())
    
    @classmethod
    def get_all_templates(cls) -> Dict[str, Dict[str, Any]]:
        """Get all SaaS integration templates"""
        templates = {}
        
        for platform in cls._integrations.keys():
            integration = cls.create_integration(platform)
            templates[f"saas_{platform.value}"] = integration.get_template_config()
        
        return templates

class WebhookHandler:
    """Handle incoming webhooks from SaaS platforms"""
    
    def __init__(self):
        self.security_manager = SecurityManager()
    
    def verify_webhook(self, platform: SaaSPlatform, payload: bytes, 
                      signature: str, secret: str) -> bool:
        """Verify webhook signature"""
        try:
            if platform == SaaSPlatform.SLACK:
                return self._verify_slack_signature(payload, signature, secret)
            elif platform == SaaSPlatform.GITHUB:
                return self._verify_github_signature(payload, signature, secret)
            elif platform == SaaSPlatform.STRIPE:
                return self._verify_stripe_signature(payload, signature, secret)
            elif platform == SaaSPlatform.HUBSPOT:
                return self._verify_hubspot_signature(payload, signature, secret)
            else:
                logger.warning(f"Webhook verification not implemented for {platform}")
                return False
        
        except Exception as e:
            logger.error(f"Webhook verification failed: {e}")
            return False
    
    def _verify_slack_signature(self, payload: bytes, signature: str, secret: str) -> bool:
        """Verify Slack webhook signature"""
        timestamp = signature.split(',')[0].split('=')[1]
        slack_signature = signature.split(',')[1].split('=')[1]
        
        basestring = f"v0:{timestamp}:{payload.decode()}"
        expected_signature = hmac.new(
            secret.encode(),
            basestring.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(f"v0={expected_signature}", f"v0={slack_signature}")
    
    def _verify_github_signature(self, payload: bytes, signature: str, secret: str) -> bool:
        """Verify GitHub webhook signature"""
        expected_signature = hmac.new(
            secret.encode(),
            payload,
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(f"sha256={expected_signature}", signature)
    
    def _verify_stripe_signature(self, payload: bytes, signature: str, secret: str) -> bool:
        """Verify Stripe webhook signature"""
        # Stripe signature verification logic
        elements = signature.split(',')
        timestamp = None
        signatures = []
        
        for element in elements:
            key, value = element.split('=')
            if key == 't':
                timestamp = value
            elif key == 'v1':
                signatures.append(value)
        
        if not timestamp or not signatures:
            return False
        
        payload_string = f"{timestamp}.{payload.decode()}"
        expected_signature = hmac.new(
            secret.encode(),
            payload_string.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return any(hmac.compare_digest(expected_signature, sig) for sig in signatures)
    
    def _verify_hubspot_signature(self, payload: bytes, signature: str, secret: str) -> bool:
        """Verify HubSpot webhook signature"""
        expected_signature = hmac.new(
            secret.encode(),
            payload,
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(expected_signature, signature)

# Export templates for integration service
def get_saas_integration_templates() -> Dict[str, Dict[str, Any]]:
    """Get all SaaS integration templates"""
    return SaaSIntegrationFactory.get_all_templates()

def get_webhook_handler() -> WebhookHandler:
    """Get webhook handler instance"""
    return WebhookHandler()