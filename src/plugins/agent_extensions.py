"""Agent Extension Plugin System

Allows extending agent capabilities with:
- Custom behaviors and skills
- Specialized domain knowledge
- Tool integrations
- Memory enhancements
- Multi-modal capabilities
"""

import asyncio
import json
import logging
from abc import abstractmethod
from typing import Any, Dict, List, Optional, Callable, Union
from dataclasses import dataclass, field
from enum import Enum

from .base import BasePlugin, PluginMetadata

logger = logging.getLogger(__name__)


class AgentCapability(Enum):
    """Types of agent capabilities"""
    REASONING = "reasoning"
    MEMORY = "memory"
    TOOL_USE = "tool_use"
    MULTIMODAL = "multimodal"
    DOMAIN_EXPERT = "domain_expert"
    WORKFLOW = "workflow"
    LEARNING = "learning"
    COLLABORATION = "collaboration"


@dataclass
class AgentTool:
    """Definition of an agent tool"""
    name: str
    description: str
    parameters: Dict[str, Any]
    function: Callable
    required_permissions: List[str] = field(default_factory=list)
    async_execution: bool = True


@dataclass
class AgentSkill:
    """Definition of an agent skill"""
    name: str
    description: str
    capability: AgentCapability
    tools: List[AgentTool] = field(default_factory=list)
    knowledge_base: Optional[str] = None
    examples: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class AgentContext:
    """Agent execution context"""
    agent_id: str
    session_id: str
    user_id: str
    conversation_history: List[Dict[str, Any]]
    memory: Dict[str, Any]
    permissions: List[str]
    metadata: Dict[str, Any] = field(default_factory=dict)


class AgentExtensionPlugin(BasePlugin):
    """Base class for agent extension plugins"""
    
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="base_agent_extension",
            version="1.0.0",
            description="Base agent extension plugin",
            author="Connect by Snash",
            plugin_type="agent_extension"
        )
    
    @abstractmethod
    async def get_skills(self) -> List[AgentSkill]:
        """Get skills provided by this extension"""
        pass
    
    @abstractmethod
    async def process_request(
        self,
        request: str,
        context: AgentContext,
        skill_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """Process agent request using extension capabilities"""
        pass
    
    async def enhance_prompt(
        self,
        base_prompt: str,
        context: AgentContext
    ) -> str:
        """Enhance base prompt with extension-specific context"""
        return base_prompt
    
    async def post_process_response(
        self,
        response: str,
        context: AgentContext
    ) -> str:
        """Post-process agent response"""
        return response


class CodeAnalysisExtension(AgentExtensionPlugin):
    """Code analysis and programming assistance extension"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.supported_languages = self.config.get('languages', [
            'python', 'javascript', 'typescript', 'java', 'go', 'rust', 'cpp'
        ])
    
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="code_analysis_extension",
            version="1.0.0",
            description="Code analysis and programming assistance",
            author="Connect by Snash",
            plugin_type="agent_extension",
            dependencies=["tree-sitter>=0.20.0", "pylint>=2.15.0"]
        )
    
    async def initialize(self) -> bool:
        """Initialize code analysis tools"""
        try:
            # Initialize syntax parsers
            self._parsers = {}
            self._initialized = True
            return True
        except Exception as e:
            self.logger.error(f"Failed to initialize code analysis: {e}")
            return False
    
    async def cleanup(self) -> None:
        """Cleanup resources"""
        self._parsers = {}
    
    async def get_skills(self) -> List[AgentSkill]:
        """Get code analysis skills"""
        return [
            AgentSkill(
                name="code_review",
                description="Analyze code for bugs, security issues, and best practices",
                capability=AgentCapability.DOMAIN_EXPERT,
                tools=[
                    AgentTool(
                        name="analyze_code",
                        description="Perform static code analysis",
                        parameters={
                            "code": {"type": "string", "description": "Code to analyze"},
                            "language": {"type": "string", "description": "Programming language"}
                        },
                        function=self._analyze_code
                    ),
                    AgentTool(
                        name="suggest_improvements",
                        description="Suggest code improvements",
                        parameters={
                            "code": {"type": "string", "description": "Code to improve"},
                            "language": {"type": "string", "description": "Programming language"}
                        },
                        function=self._suggest_improvements
                    )
                ]
            ),
            AgentSkill(
                name="code_generation",
                description="Generate code based on specifications",
                capability=AgentCapability.TOOL_USE,
                tools=[
                    AgentTool(
                        name="generate_function",
                        description="Generate function implementation",
                        parameters={
                            "specification": {"type": "string", "description": "Function specification"},
                            "language": {"type": "string", "description": "Programming language"}
                        },
                        function=self._generate_function
                    ),
                    AgentTool(
                        name="generate_tests",
                        description="Generate unit tests for code",
                        parameters={
                            "code": {"type": "string", "description": "Code to test"},
                            "language": {"type": "string", "description": "Programming language"}
                        },
                        function=self._generate_tests
                    )
                ]
            )
        ]
    
    async def process_request(
        self,
        request: str,
        context: AgentContext,
        skill_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """Process code-related requests"""
        # Extract code from request
        code_blocks = self._extract_code_blocks(request)
        
        if not code_blocks:
            return {
                "success": False,
                "error": "No code found in request"
            }
        
        results = []
        for code_block in code_blocks:
            if skill_name == "code_review" or "review" in request.lower():
                result = await self._analyze_code(code_block['code'], code_block['language'])
            elif skill_name == "code_generation" or "generate" in request.lower():
                result = await self._generate_function(request, code_block['language'])
            else:
                result = await self._analyze_code(code_block['code'], code_block['language'])
            
            results.append(result)
        
        return {
            "success": True,
            "results": results
        }
    
    async def _analyze_code(self, code: str, language: str) -> Dict[str, Any]:
        """Analyze code for issues"""
        issues = []
        suggestions = []
        
        # Basic analysis (can be extended with real tools)
        if language == "python":
            # Check for common Python issues
            if "import *" in code:
                issues.append({
                    "type": "style",
                    "message": "Avoid wildcard imports",
                    "severity": "warning"
                })
            
            if "eval(" in code or "exec(" in code:
                issues.append({
                    "type": "security",
                    "message": "Avoid using eval() or exec()",
                    "severity": "error"
                })
        
        return {
            "language": language,
            "issues": issues,
            "suggestions": suggestions,
            "metrics": {
                "lines": len(code.split('\n')),
                "complexity": self._calculate_complexity(code)
            }
        }
    
    async def _suggest_improvements(self, code: str, language: str) -> Dict[str, Any]:
        """Suggest code improvements"""
        improvements = []
        
        # Basic improvement suggestions
        if language == "python":
            if "for i in range(len(" in code:
                improvements.append({
                    "type": "pythonic",
                    "message": "Use enumerate() instead of range(len())",
                    "example": "for i, item in enumerate(items):"
                })
        
        return {
            "improvements": improvements
        }
    
    async def _generate_function(self, specification: str, language: str) -> Dict[str, Any]:
        """Generate function based on specification"""
        # This would integrate with LLM for actual code generation
        return {
            "generated_code": f"# Generated {language} function\n# Based on: {specification}\npass",
            "language": language,
            "specification": specification
        }
    
    async def _generate_tests(self, code: str, language: str) -> Dict[str, Any]:
        """Generate unit tests for code"""
        # This would integrate with LLM for test generation
        return {
            "test_code": f"# Generated {language} tests\n# For code: {code[:50]}...\npass",
            "language": language,
            "test_framework": "pytest" if language == "python" else "jest"
        }
    
    def _extract_code_blocks(self, text: str) -> List[Dict[str, str]]:
        """Extract code blocks from text"""
        import re
        
        # Find code blocks with language specification
        pattern = r'```(\w+)?\n([^`]+)```'
        matches = re.findall(pattern, text, re.MULTILINE | re.DOTALL)
        
        code_blocks = []
        for language, code in matches:
            code_blocks.append({
                'language': language or 'text',
                'code': code.strip()
            })
        
        return code_blocks
    
    def _calculate_complexity(self, code: str) -> int:
        """Calculate basic code complexity"""
        # Simple complexity calculation
        complexity_keywords = ['if', 'elif', 'else', 'for', 'while', 'try', 'except']
        complexity = 1  # Base complexity
        
        for keyword in complexity_keywords:
            complexity += code.count(keyword)
        
        return complexity


class DataAnalysisExtension(AgentExtensionPlugin):
    """Data analysis and visualization extension"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.max_dataset_size = self.config.get('max_dataset_size', 10000)
    
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="data_analysis_extension",
            version="1.0.0",
            description="Data analysis and visualization capabilities",
            author="Connect by Snash",
            plugin_type="agent_extension",
            dependencies=["pandas>=1.5.0", "numpy>=1.21.0", "matplotlib>=3.5.0"]
        )
    
    async def initialize(self) -> bool:
        """Initialize data analysis tools"""
        try:
            import pandas as pd
            import numpy as np
            import matplotlib.pyplot as plt
            
            self._pd = pd
            self._np = np
            self._plt = plt
            self._initialized = True
            return True
        except ImportError as e:
            self.logger.error(f"Required libraries not installed: {e}")
            return False
    
    async def cleanup(self) -> None:
        """Cleanup resources"""
        pass
    
    async def get_skills(self) -> List[AgentSkill]:
        """Get data analysis skills"""
        return [
            AgentSkill(
                name="data_exploration",
                description="Explore and analyze datasets",
                capability=AgentCapability.DOMAIN_EXPERT,
                tools=[
                    AgentTool(
                        name="analyze_dataset",
                        description="Perform exploratory data analysis",
                        parameters={
                            "data": {"type": "object", "description": "Dataset to analyze"},
                            "columns": {"type": "array", "description": "Columns to focus on"}
                        },
                        function=self._analyze_dataset
                    ),
                    AgentTool(
                        name="generate_summary",
                        description="Generate statistical summary",
                        parameters={
                            "data": {"type": "object", "description": "Dataset to summarize"}
                        },
                        function=self._generate_summary
                    )
                ]
            ),
            AgentSkill(
                name="data_visualization",
                description="Create data visualizations",
                capability=AgentCapability.MULTIMODAL,
                tools=[
                    AgentTool(
                        name="create_chart",
                        description="Create various types of charts",
                        parameters={
                            "data": {"type": "object", "description": "Data to visualize"},
                            "chart_type": {"type": "string", "description": "Type of chart"},
                            "x_column": {"type": "string", "description": "X-axis column"},
                            "y_column": {"type": "string", "description": "Y-axis column"}
                        },
                        function=self._create_chart
                    )
                ]
            )
        ]
    
    async def process_request(
        self,
        request: str,
        context: AgentContext,
        skill_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """Process data analysis requests"""
        # This would parse the request and determine what analysis to perform
        return {
            "success": True,
            "message": "Data analysis request processed",
            "request": request
        }
    
    async def _analyze_dataset(self, data: Any, columns: Optional[List[str]] = None) -> Dict[str, Any]:
        """Analyze dataset"""
        if not hasattr(data, 'describe'):  # Check if it's pandas-like
            return {"error": "Invalid dataset format"}
        
        analysis = {
            "shape": data.shape,
            "columns": list(data.columns),
            "dtypes": data.dtypes.to_dict(),
            "missing_values": data.isnull().sum().to_dict(),
            "summary_stats": data.describe().to_dict()
        }
        
        if columns:
            analysis["focused_columns"] = {
                col: data[col].describe().to_dict()
                for col in columns if col in data.columns
            }
        
        return analysis
    
    async def _generate_summary(self, data: Any) -> Dict[str, Any]:
        """Generate dataset summary"""
        if not hasattr(data, 'describe'):
            return {"error": "Invalid dataset format"}
        
        return {
            "total_rows": len(data),
            "total_columns": len(data.columns),
            "numeric_columns": len(data.select_dtypes(include=[self._np.number]).columns),
            "categorical_columns": len(data.select_dtypes(include=['object']).columns),
            "memory_usage": data.memory_usage(deep=True).sum(),
            "completeness": (1 - data.isnull().sum().sum() / (len(data) * len(data.columns))) * 100
        }
    
    async def _create_chart(self, data: Any, chart_type: str, x_column: str, y_column: str) -> Dict[str, Any]:
        """Create data visualization"""
        try:
            fig, ax = self._plt.subplots(figsize=(10, 6))
            
            if chart_type == "scatter":
                ax.scatter(data[x_column], data[y_column])
            elif chart_type == "line":
                ax.plot(data[x_column], data[y_column])
            elif chart_type == "bar":
                ax.bar(data[x_column], data[y_column])
            else:
                return {"error": f"Unsupported chart type: {chart_type}"}
            
            ax.set_xlabel(x_column)
            ax.set_ylabel(y_column)
            ax.set_title(f"{chart_type.title()} Chart: {x_column} vs {y_column}")
            
            # Save chart (in real implementation, would return image data)
            chart_path = f"/tmp/chart_{hash(str(data))}.png"
            fig.savefig(chart_path)
            self._plt.close(fig)
            
            return {
                "chart_type": chart_type,
                "chart_path": chart_path,
                "x_column": x_column,
                "y_column": y_column
            }
        
        except Exception as e:
            return {"error": f"Chart creation failed: {str(e)}"}


class WebSearchExtension(AgentExtensionPlugin):
    """Web search and information retrieval extension"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.search_api_key = self.config.get('search_api_key')
        self.max_results = self.config.get('max_results', 10)
    
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="web_search_extension",
            version="1.0.0",
            description="Web search and information retrieval",
            author="Connect by Snash",
            plugin_type="agent_extension",
            dependencies=["aiohttp>=3.8.0", "beautifulsoup4>=4.11.0"]
        )
    
    async def initialize(self) -> bool:
        """Initialize web search client"""
        try:
            import aiohttp
            from bs4 import BeautifulSoup
            
            self._session = aiohttp.ClientSession()
            self._soup = BeautifulSoup
            self._initialized = True
            return True
        except ImportError as e:
            self.logger.error(f"Required libraries not installed: {e}")
            return False
    
    async def cleanup(self) -> None:
        """Cleanup resources"""
        if hasattr(self, '_session'):
            await self._session.close()
    
    async def get_skills(self) -> List[AgentSkill]:
        """Get web search skills"""
        return [
            AgentSkill(
                name="web_search",
                description="Search the web for information",
                capability=AgentCapability.TOOL_USE,
                tools=[
                    AgentTool(
                        name="search_web",
                        description="Search the web for information",
                        parameters={
                            "query": {"type": "string", "description": "Search query"},
                            "max_results": {"type": "integer", "description": "Maximum results"}
                        },
                        function=self._search_web
                    ),
                    AgentTool(
                        name="extract_content",
                        description="Extract content from web page",
                        parameters={
                            "url": {"type": "string", "description": "URL to extract content from"}
                        },
                        function=self._extract_content
                    )
                ]
            )
        ]
    
    async def process_request(
        self,
        request: str,
        context: AgentContext,
        skill_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """Process web search requests"""
        # Extract search query from request
        query = self._extract_search_query(request)
        
        if not query:
            return {
                "success": False,
                "error": "No search query found in request"
            }
        
        results = await self._search_web(query, self.max_results)
        
        return {
            "success": True,
            "query": query,
            "results": results
        }
    
    async def _search_web(self, query: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """Search the web"""
        # This is a placeholder - would integrate with actual search APIs
        return [
            {
                "title": f"Search result for: {query}",
                "url": "https://example.com",
                "snippet": f"This is a search result snippet for query: {query}",
                "relevance_score": 0.95
            }
        ]
    
    async def _extract_content(self, url: str) -> Dict[str, Any]:
        """Extract content from web page"""
        try:
            async with self._session.get(url) as response:
                html = await response.text()
                soup = self._soup(html, 'html.parser')
                
                # Extract main content
                title = soup.find('title')
                title_text = title.get_text() if title else "No title"
                
                # Remove script and style elements
                for script in soup(["script", "style"]):
                    script.decompose()
                
                text = soup.get_text()
                lines = (line.strip() for line in text.splitlines())
                chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
                text = ' '.join(chunk for chunk in chunks if chunk)
                
                return {
                    "url": url,
                    "title": title_text,
                    "content": text[:5000],  # Limit content length
                    "word_count": len(text.split())
                }
        
        except Exception as e:
            return {
                "url": url,
                "error": f"Failed to extract content: {str(e)}"
            }
    
    def _extract_search_query(self, request: str) -> Optional[str]:
        """Extract search query from request"""
        # Simple extraction - can be improved with NLP
        search_indicators = ["search for", "find", "look up", "what is", "tell me about"]
        
        request_lower = request.lower()
        for indicator in search_indicators:
            if indicator in request_lower:
                # Extract text after the indicator
                start_idx = request_lower.find(indicator) + len(indicator)
                query = request[start_idx:].strip()
                return query
        
        # If no indicator found, use the entire request as query
        return request.strip()