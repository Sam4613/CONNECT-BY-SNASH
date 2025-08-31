from flask import jsonify, request
from typing import Any, Dict, List, Optional, Union
from datetime import datetime
import json
from enum import Enum

class ResponseStatus(Enum):
    """Standard response status codes."""
    SUCCESS = "success"
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"

class APIResponse:
    """Standardized API response builder."""
    
    def __init__(self):
        self.response_data = {
            'timestamp': datetime.utcnow().isoformat(),
            'request_id': self._generate_request_id()
        }
    
    def _generate_request_id(self) -> str:
        """Generate a unique request ID."""
        import uuid
        return str(uuid.uuid4())
    
    def success(self, 
                data: Any = None, 
                message: str = "Operation completed successfully",
                meta: Dict[str, Any] = None,
                status_code: int = 200) -> tuple:
        """Create a success response."""
        response = {
            **self.response_data,
            'status': ResponseStatus.SUCCESS.value,
            'message': message,
            'data': data
        }
        
        if meta:
            response['meta'] = meta
            
        return jsonify(response), status_code
    
    def error(self, 
              message: str = "An error occurred",
              error_code: str = None,
              details: Dict[str, Any] = None,
              status_code: int = 400) -> tuple:
        """Create an error response."""
        response = {
            **self.response_data,
            'status': ResponseStatus.ERROR.value,
            'message': message,
            'error': {
                'code': error_code,
                'details': details
            }
        }
        
        return jsonify(response), status_code
    
    def validation_error(self, 
                        errors: Dict[str, List[str]],
                        message: str = "Validation failed") -> tuple:
        """Create a validation error response."""
        return self.error(
            message=message,
            error_code="VALIDATION_ERROR",
            details={'validation_errors': errors},
            status_code=422
        )
    
    def not_found(self, 
                  resource: str = "Resource",
                  resource_id: str = None) -> tuple:
        """Create a not found response."""
        message = f"{resource} not found"
        if resource_id:
            message += f" (ID: {resource_id})"
            
        return self.error(
            message=message,
            error_code="NOT_FOUND",
            status_code=404
        )
    
    def unauthorized(self, message: str = "Authentication required") -> tuple:
        """Create an unauthorized response."""
        return self.error(
            message=message,
            error_code="UNAUTHORIZED",
            status_code=401
        )
    
    def forbidden(self, message: str = "Access denied") -> tuple:
        """Create a forbidden response."""
        return self.error(
            message=message,
            error_code="FORBIDDEN",
            status_code=403
        )
    
    def conflict(self, 
                 message: str = "Resource conflict",
                 details: Dict[str, Any] = None) -> tuple:
        """Create a conflict response."""
        return self.error(
            message=message,
            error_code="CONFLICT",
            details=details,
            status_code=409
        )
    
    def rate_limited(self, 
                     message: str = "Rate limit exceeded",
                     retry_after: int = None) -> tuple:
        """Create a rate limit response."""
        details = {}
        if retry_after:
            details['retry_after'] = retry_after
            
        response, status_code = self.error(
            message=message,
            error_code="RATE_LIMITED",
            details=details,
            status_code=429
        )
        
        if retry_after:
            response.headers['Retry-After'] = str(retry_after)
            
        return response, status_code
    
    def server_error(self, 
                     message: str = "Internal server error",
                     error_id: str = None) -> tuple:
        """Create a server error response."""
        details = {}
        if error_id:
            details['error_id'] = error_id
            
        return self.error(
            message=message,
            error_code="INTERNAL_ERROR",
            details=details,
            status_code=500
        )
    
    def paginated_response(self, 
                          data: List[Any],
                          page: int,
                          per_page: int,
                          total: int,
                          message: str = "Data retrieved successfully") -> tuple:
        """Create a paginated response."""
        total_pages = (total + per_page - 1) // per_page
        
        meta = {
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': total,
                'total_pages': total_pages,
                'has_next': page < total_pages,
                'has_prev': page > 1
            }
        }
        
        return self.success(
            data=data,
            message=message,
            meta=meta
        )
    
    def created(self, 
                data: Any = None,
                message: str = "Resource created successfully",
                location: str = None) -> tuple:
        """Create a resource created response."""
        response, _ = self.success(
            data=data,
            message=message,
            status_code=201
        )
        
        if location:
            response.headers['Location'] = location
            
        return response, 201
    
    def accepted(self, 
                 data: Any = None,
                 message: str = "Request accepted for processing") -> tuple:
        """Create an accepted response for async operations."""
        return self.success(
            data=data,
            message=message,
            status_code=202
        )
    
    def no_content(self) -> tuple:
        """Create a no content response."""
        return '', 204

class ErrorResponse:
    """Specialized error response builder."""
    
    @staticmethod
    def bad_request(message: str = "Bad request", details: Dict[str, Any] = None) -> tuple:
        """400 Bad Request."""
        return APIResponse().error(message, "BAD_REQUEST", details, 400)
    
    @staticmethod
    def unauthorized(message: str = "Authentication required") -> tuple:
        """401 Unauthorized."""
        return APIResponse().unauthorized(message)
    
    @staticmethod
    def forbidden(message: str = "Access denied") -> tuple:
        """403 Forbidden."""
        return APIResponse().forbidden(message)
    
    @staticmethod
    def not_found(resource: str = "Resource", resource_id: str = None) -> tuple:
        """404 Not Found."""
        return APIResponse().not_found(resource, resource_id)
    
    @staticmethod
    def method_not_allowed(method: str = None) -> tuple:
        """405 Method Not Allowed."""
        message = "Method not allowed"
        if method:
            message += f": {method}"
        return APIResponse().error(message, "METHOD_NOT_ALLOWED", status_code=405)
    
    @staticmethod
    def conflict(message: str = "Resource conflict", details: Dict[str, Any] = None) -> tuple:
        """409 Conflict."""
        return APIResponse().conflict(message, details)
    
    @staticmethod
    def unprocessable_entity(errors: Dict[str, List[str]]) -> tuple:
        """422 Unprocessable Entity."""
        return APIResponse().validation_error(errors)
    
    @staticmethod
    def rate_limited(retry_after: int = None) -> tuple:
        """429 Too Many Requests."""
        return APIResponse().rate_limited(retry_after=retry_after)
    
    @staticmethod
    def internal_error(message: str = "Internal server error", error_id: str = None) -> tuple:
        """500 Internal Server Error."""
        return APIResponse().server_error(message, error_id)
    
    @staticmethod
    def not_implemented(message: str = "Feature not implemented") -> tuple:
        """501 Not Implemented."""
        return APIResponse().error(message, "NOT_IMPLEMENTED", status_code=501)
    
    @staticmethod
    def service_unavailable(message: str = "Service temporarily unavailable") -> tuple:
        """503 Service Unavailable."""
        return APIResponse().error(message, "SERVICE_UNAVAILABLE", status_code=503)

class SuccessResponse:
    """Specialized success response builder."""
    
    @staticmethod
    def ok(data: Any = None, message: str = "Success") -> tuple:
        """200 OK."""
        return APIResponse().success(data, message, status_code=200)
    
    @staticmethod
    def created(data: Any = None, message: str = "Resource created", location: str = None) -> tuple:
        """201 Created."""
        return APIResponse().created(data, message, location)
    
    @staticmethod
    def accepted(data: Any = None, message: str = "Request accepted") -> tuple:
        """202 Accepted."""
        return APIResponse().accepted(data, message)
    
    @staticmethod
    def no_content() -> tuple:
        """204 No Content."""
        return APIResponse().no_content()

def format_validation_errors(errors: Dict[str, Any]) -> Dict[str, List[str]]:
    """Format validation errors for consistent response structure."""
    formatted_errors = {}
    
    for field, error_list in errors.items():
        if isinstance(error_list, list):
            formatted_errors[field] = [str(error) for error in error_list]
        else:
            formatted_errors[field] = [str(error_list)]
    
    return formatted_errors

def handle_exception(e: Exception) -> tuple:
    """Handle exceptions and return appropriate error responses."""
    import traceback
    
    # Log the exception
    error_id = APIResponse()._generate_request_id()
    
    # Different handling based on exception type
    if isinstance(e, ValueError):
        return ErrorResponse.bad_request(str(e))
    elif isinstance(e, PermissionError):
        return ErrorResponse.forbidden(str(e))
    elif isinstance(e, FileNotFoundError):
        return ErrorResponse.not_found("File")
    elif isinstance(e, ConnectionError):
        return ErrorResponse.service_unavailable("External service unavailable")
    else:
        # Generic server error
        return ErrorResponse.internal_error(error_id=error_id)

def json_response(data: Any, status_code: int = 200, headers: Dict[str, str] = None) -> tuple:
    """Create a JSON response with optional headers."""
    response = jsonify(data)
    
    if headers:
        for key, value in headers.items():
            response.headers[key] = value
    
    return response, status_code

def csv_response(data: str, filename: str = "export.csv") -> tuple:
    """Create a CSV response for data export."""
    from flask import Response
    
    response = Response(
        data,
        mimetype='text/csv',
        headers={
            'Content-Disposition': f'attachment; filename={filename}'
        }
    )
    
    return response, 200

def file_response(file_path: str, filename: str = None, as_attachment: bool = True) -> tuple:
    """Create a file download response."""
    from flask import send_file
    import os
    
    if not os.path.exists(file_path):
        return ErrorResponse.not_found("File")
    
    return send_file(
        file_path,
        as_attachment=as_attachment,
        download_name=filename
    ), 200

# Convenience functions for common responses
def success(data: Any = None, message: str = "Success") -> tuple:
    """Quick success response."""
    return SuccessResponse.ok(data, message)

def error(message: str, status_code: int = 400) -> tuple:
    """Quick error response."""
    return APIResponse().error(message, status_code=status_code)

def not_found(resource: str = "Resource") -> tuple:
    """Quick not found response."""
    return ErrorResponse.not_found(resource)

def unauthorized() -> tuple:
    """Quick unauthorized response."""
    return ErrorResponse.unauthorized()

def forbidden() -> tuple:
    """Quick forbidden response."""
    return ErrorResponse.forbidden()