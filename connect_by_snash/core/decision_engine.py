# Connect by Snash - Decision Engine
# Intelligent Decision Making and Workflow Routing System

import asyncio
import uuid
import json
import re
from typing import Dict, List, Optional, Any, Union, Callable, Tuple
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
import threading
import logging
from collections import defaultdict, deque
import operator
import ast
import math
import statistics
from functools import partial
import weakref

class DecisionType(str, Enum):
    """Decision type enumeration"""
    CONDITIONAL = "conditional"
    ROUTING = "routing"
    OPTIMIZATION = "optimization"
    CLASSIFICATION = "classification"
    PREDICTION = "prediction"
    RECOMMENDATION = "recommendation"
    VALIDATION = "validation"
    TRANSFORMATION = "transformation"

class ConditionOperator(str, Enum):
    """Condition operator enumeration"""
    EQUALS = "eq"
    NOT_EQUALS = "ne"
    GREATER_THAN = "gt"
    GREATER_EQUAL = "ge"
    LESS_THAN = "lt"
    LESS_EQUAL = "le"
    CONTAINS = "contains"
    NOT_CONTAINS = "not_contains"
    STARTS_WITH = "starts_with"
    ENDS_WITH = "ends_with"
    REGEX_MATCH = "regex_match"
    IN_LIST = "in"
    NOT_IN_LIST = "not_in"
    IS_NULL = "is_null"
    IS_NOT_NULL = "is_not_null"
    IS_EMPTY = "is_empty"
    IS_NOT_EMPTY = "is_not_empty"

class LogicalOperator(str, Enum):
    """Logical operator enumeration"""
    AND = "and"
    OR = "or"
    NOT = "not"
    XOR = "xor"

class RoutingStrategy(str, Enum):
    """Routing strategy enumeration"""
    FIRST_MATCH = "first_match"
    BEST_MATCH = "best_match"
    ALL_MATCHES = "all_matches"
    WEIGHTED_RANDOM = "weighted_random"
    ROUND_ROBIN = "round_robin"
    LOAD_BALANCED = "load_balanced"
    PRIORITY_BASED = "priority_based"

@dataclass
class Condition:
    """Individual condition specification"""
    field_path: str  # e.g., "user.age", "request.headers.content-type"
    operator: ConditionOperator
    value: Any
    case_sensitive: bool = True
    negate: bool = False
    weight: float = 1.0
    description: Optional[str] = None

@dataclass
class ConditionGroup:
    """Group of conditions with logical operators"""
    conditions: List[Union[Condition, 'ConditionGroup']]
    logical_operator: LogicalOperator = LogicalOperator.AND
    weight: float = 1.0
    description: Optional[str] = None

@dataclass
class DecisionRule:
    """Complete decision rule specification"""
    id: str
    name: str
    description: Optional[str] = None
    
    # Rule conditions
    condition_group: Optional[ConditionGroup] = None
    custom_evaluator: Optional[Callable] = None
    
    # Rule actions
    action_type: str = "route"  # route, transform, validate, etc.
    action_config: Dict[str, Any] = field(default_factory=dict)
    
    # Rule metadata
    priority: int = 0
    weight: float = 1.0
    enabled: bool = True
    tags: List[str] = field(default_factory=list)
    
    # Performance tracking
    execution_count: int = 0
    success_count: int = 0
    failure_count: int = 0
    average_execution_time: float = 0.0
    
    # Temporal constraints
    valid_from: Optional[datetime] = None
    valid_until: Optional[datetime] = None
    
    # Context constraints
    required_context: List[str] = field(default_factory=list)
    context_filters: Dict[str, Any] = field(default_factory=dict)

@dataclass
class DecisionContext:
    """Decision evaluation context"""
    context_id: str
    data: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Execution context
    workflow_id: Optional[str] = None
    agent_id: Optional[str] = None
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    
    # Temporal context
    timestamp: datetime = field(default_factory=datetime.utcnow)
    timezone: Optional[str] = None
    
    # Performance context
    execution_history: List[Dict[str, Any]] = field(default_factory=list)
    performance_metrics: Dict[str, float] = field(default_factory=dict)
    
    # State context
    current_state: Optional[str] = None
    previous_states: List[str] = field(default_factory=list)
    state_transitions: List[Dict[str, Any]] = field(default_factory=list)

@dataclass
class DecisionResult:
    """Decision evaluation result"""
    decision_id: str
    context_id: str
    
    # Decision outcome
    matched_rules: List[str] = field(default_factory=list)
    selected_action: Optional[str] = None
    action_config: Dict[str, Any] = field(default_factory=dict)
    
    # Evaluation details
    evaluation_score: float = 0.0
    confidence_score: float = 0.0
    rule_scores: Dict[str, float] = field(default_factory=dict)
    
    # Execution metadata
    execution_time: Optional[timedelta] = None
    evaluated_rules: int = 0
    matched_conditions: int = 0
    
    # Reasoning
    reasoning: List[str] = field(default_factory=list)
    debug_info: Dict[str, Any] = field(default_factory=dict)
    
    # Recommendations
    alternative_actions: List[Dict[str, Any]] = field(default_factory=list)
    optimization_suggestions: List[str] = field(default_factory=list)

class ConditionEvaluator:
    """Advanced condition evaluation engine"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # Operator implementations
        self.operators = {
            ConditionOperator.EQUALS: self._op_equals,
            ConditionOperator.NOT_EQUALS: self._op_not_equals,
            ConditionOperator.GREATER_THAN: self._op_greater_than,
            ConditionOperator.GREATER_EQUAL: self._op_greater_equal,
            ConditionOperator.LESS_THAN: self._op_less_than,
            ConditionOperator.LESS_EQUAL: self._op_less_equal,
            ConditionOperator.CONTAINS: self._op_contains,
            ConditionOperator.NOT_CONTAINS: self._op_not_contains,
            ConditionOperator.STARTS_WITH: self._op_starts_with,
            ConditionOperator.ENDS_WITH: self._op_ends_with,
            ConditionOperator.REGEX_MATCH: self._op_regex_match,
            ConditionOperator.IN_LIST: self._op_in_list,
            ConditionOperator.NOT_IN_LIST: self._op_not_in_list,
            ConditionOperator.IS_NULL: self._op_is_null,
            ConditionOperator.IS_NOT_NULL: self._op_is_not_null,
            ConditionOperator.IS_EMPTY: self._op_is_empty,
            ConditionOperator.IS_NOT_EMPTY: self._op_is_not_empty,
        }
        
        # Compiled regex cache
        self._regex_cache: Dict[str, re.Pattern] = {}
    
    def evaluate_condition(self, condition: Condition, context: DecisionContext) -> Tuple[bool, float]:
        """Evaluate a single condition
        
        Args:
            condition: Condition to evaluate
            context: Decision context
            
        Returns:
            Tuple[bool, float]: (result, confidence_score)
        """
        
        try:
            # Extract field value from context
            field_value = self._extract_field_value(condition.field_path, context)
            
            # Apply operator
            operator_func = self.operators.get(condition.operator)
            if not operator_func:
                raise ValueError(f"Unknown operator: {condition.operator}")
            
            result = operator_func(field_value, condition.value, condition.case_sensitive)
            
            # Apply negation if specified
            if condition.negate:
                result = not result
            
            # Calculate confidence score based on condition specificity
            confidence = self._calculate_condition_confidence(condition, field_value)
            
            return result, confidence
            
        except Exception as e:
            self.logger.error(f"Condition evaluation failed: {str(e)}")
            return False, 0.0
    
    def evaluate_condition_group(
        self,
        condition_group: ConditionGroup,
        context: DecisionContext
    ) -> Tuple[bool, float, Dict[str, Any]]:
        """Evaluate a group of conditions
        
        Args:
            condition_group: Group of conditions
            context: Decision context
            
        Returns:
            Tuple[bool, float, Dict[str, Any]]: (result, confidence, debug_info)
        """
        
        results = []
        confidences = []
        debug_info = {
            "condition_results": [],
            "logical_operator": condition_group.logical_operator,
            "group_weight": condition_group.weight
        }
        
        # Evaluate each condition/sub-group
        for item in condition_group.conditions:
            if isinstance(item, Condition):
                result, confidence = self.evaluate_condition(item, context)
                results.append(result)
                confidences.append(confidence * item.weight)
                
                debug_info["condition_results"].append({
                    "condition": f"{item.field_path} {item.operator} {item.value}",
                    "result": result,
                    "confidence": confidence,
                    "weight": item.weight
                })
                
            elif isinstance(item, ConditionGroup):
                result, confidence, sub_debug = self.evaluate_condition_group(item, context)
                results.append(result)
                confidences.append(confidence * item.weight)
                
                debug_info["condition_results"].append({
                    "sub_group": True,
                    "result": result,
                    "confidence": confidence,
                    "weight": item.weight,
                    "debug_info": sub_debug
                })
        
        # Apply logical operator
        if condition_group.logical_operator == LogicalOperator.AND:
            final_result = all(results)
            # For AND, confidence is the minimum of all confidences
            final_confidence = min(confidences) if confidences else 0.0
            
        elif condition_group.logical_operator == LogicalOperator.OR:
            final_result = any(results)
            # For OR, confidence is the maximum of all confidences
            final_confidence = max(confidences) if confidences else 0.0
            
        elif condition_group.logical_operator == LogicalOperator.NOT:
            # NOT should only have one condition
            final_result = not results[0] if results else False
            final_confidence = confidences[0] if confidences else 0.0
            
        elif condition_group.logical_operator == LogicalOperator.XOR:
            # XOR: exactly one condition should be true
            true_count = sum(1 for r in results if r)
            final_result = true_count == 1
            # For XOR, confidence is average of all confidences
            final_confidence = statistics.mean(confidences) if confidences else 0.0
        
        else:
            final_result = False
            final_confidence = 0.0
        
        # Apply group weight
        final_confidence *= condition_group.weight
        
        debug_info["final_result"] = final_result
        debug_info["final_confidence"] = final_confidence
        
        return final_result, final_confidence, debug_info
    
    def _extract_field_value(self, field_path: str, context: DecisionContext) -> Any:
        """Extract field value from context using dot notation"""
        
        # Start with context data
        current_value = context.data
        
        # Handle special context fields
        if field_path.startswith("metadata."):
            current_value = context.metadata
            field_path = field_path[9:]  # Remove "metadata." prefix
        elif field_path.startswith("context."):
            # Direct context field access
            field_name = field_path[8:]  # Remove "context." prefix
            return getattr(context, field_name, None)
        
        # Navigate through nested fields
        for field_name in field_path.split("."):
            if isinstance(current_value, dict):
                current_value = current_value.get(field_name)
            elif hasattr(current_value, field_name):
                current_value = getattr(current_value, field_name)
            else:
                return None
            
            if current_value is None:
                break
        
        return current_value
    
    def _calculate_condition_confidence(self, condition: Condition, field_value: Any) -> float:
        """Calculate confidence score for a condition based on specificity"""
        
        base_confidence = 0.8
        
        # Adjust based on operator specificity
        operator_weights = {
            ConditionOperator.EQUALS: 1.0,
            ConditionOperator.NOT_EQUALS: 0.9,
            ConditionOperator.GREATER_THAN: 0.8,
            ConditionOperator.LESS_THAN: 0.8,
            ConditionOperator.CONTAINS: 0.7,
            ConditionOperator.REGEX_MATCH: 0.9,
            ConditionOperator.IN_LIST: 0.8,
            ConditionOperator.IS_NULL: 1.0,
            ConditionOperator.IS_NOT_NULL: 0.9,
        }
        
        operator_weight = operator_weights.get(condition.operator, 0.7)
        
        # Adjust based on field value type and specificity
        if field_value is None:
            type_weight = 0.5
        elif isinstance(field_value, (int, float)):
            type_weight = 0.9
        elif isinstance(field_value, str):
            # Longer strings are more specific
            type_weight = min(0.9, 0.5 + len(field_value) * 0.01)
        elif isinstance(field_value, (list, dict)):
            type_weight = 0.8
        else:
            type_weight = 0.7
        
        return base_confidence * operator_weight * type_weight * condition.weight
    
    # Operator implementations
    def _op_equals(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        if isinstance(field_value, str) and isinstance(condition_value, str) and not case_sensitive:
            return field_value.lower() == condition_value.lower()
        return field_value == condition_value
    
    def _op_not_equals(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        return not self._op_equals(field_value, condition_value, case_sensitive)
    
    def _op_greater_than(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        try:
            return field_value > condition_value
        except (TypeError, ValueError):
            return False
    
    def _op_greater_equal(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        try:
            return field_value >= condition_value
        except (TypeError, ValueError):
            return False
    
    def _op_less_than(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        try:
            return field_value < condition_value
        except (TypeError, ValueError):
            return False
    
    def _op_less_equal(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        try:
            return field_value <= condition_value
        except (TypeError, ValueError):
            return False
    
    def _op_contains(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        if field_value is None:
            return False
        
        field_str = str(field_value)
        condition_str = str(condition_value)
        
        if not case_sensitive:
            field_str = field_str.lower()
            condition_str = condition_str.lower()
        
        return condition_str in field_str
    
    def _op_not_contains(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        return not self._op_contains(field_value, condition_value, case_sensitive)
    
    def _op_starts_with(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        if field_value is None:
            return False
        
        field_str = str(field_value)
        condition_str = str(condition_value)
        
        if not case_sensitive:
            field_str = field_str.lower()
            condition_str = condition_str.lower()
        
        return field_str.startswith(condition_str)
    
    def _op_ends_with(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        if field_value is None:
            return False
        
        field_str = str(field_value)
        condition_str = str(condition_value)
        
        if not case_sensitive:
            field_str = field_str.lower()
            condition_str = condition_str.lower()
        
        return field_str.endswith(condition_str)
    
    def _op_regex_match(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        if field_value is None:
            return False
        
        field_str = str(field_value)
        pattern_str = str(condition_value)
        
        # Get compiled regex from cache
        cache_key = f"{pattern_str}_{case_sensitive}"
        if cache_key not in self._regex_cache:
            flags = 0 if case_sensitive else re.IGNORECASE
            try:
                self._regex_cache[cache_key] = re.compile(pattern_str, flags)
            except re.error:
                return False
        
        pattern = self._regex_cache[cache_key]
        return bool(pattern.search(field_str))
    
    def _op_in_list(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        if not isinstance(condition_value, (list, tuple, set)):
            return False
        
        if not case_sensitive and isinstance(field_value, str):
            field_value = field_value.lower()
            condition_value = [str(v).lower() if isinstance(v, str) else v for v in condition_value]
        
        return field_value in condition_value
    
    def _op_not_in_list(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        return not self._op_in_list(field_value, condition_value, case_sensitive)
    
    def _op_is_null(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        return field_value is None
    
    def _op_is_not_null(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        return field_value is not None
    
    def _op_is_empty(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        if field_value is None:
            return True
        
        if isinstance(field_value, (str, list, dict, tuple, set)):
            return len(field_value) == 0
        
        return False
    
    def _op_is_not_empty(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        return not self._op_is_empty(field_value, condition_value, case_sensitive)

class DecisionEngine:
    """Intelligent Decision Making and Workflow Routing System
    
    Provides advanced decision-making capabilities including conditional routing,
    rule-based evaluation, optimization strategies, and adaptive learning.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Core components
        self.condition_evaluator = ConditionEvaluator()
        
        # Rule management
        self.rules: Dict[str, DecisionRule] = {}
        self.rule_groups: Dict[str, List[str]] = {}  # group_name -> rule_ids
        
        # Decision history and analytics
        self.decision_history: List[DecisionResult] = []
        self.rule_performance: Dict[str, Dict[str, Any]] = defaultdict(dict)
        
        # Routing strategies
        self.routing_strategies = {
            RoutingStrategy.FIRST_MATCH: self._route_first_match,
            RoutingStrategy.BEST_MATCH: self._route_best_match,
            RoutingStrategy.ALL_MATCHES: self._route_all_matches,
            RoutingStrategy.WEIGHTED_RANDOM: self._route_weighted_random,
            RoutingStrategy.ROUND_ROBIN: self._route_round_robin,
            RoutingStrategy.LOAD_BALANCED: self._route_load_balanced,
            RoutingStrategy.PRIORITY_BASED: self._route_priority_based,
        }
        
        # Performance tracking
        self.metrics = {
            "total_decisions": 0,
            "successful_decisions": 0,
            "failed_decisions": 0,
            "average_decision_time": 0.0,
            "rule_hit_rates": {},
            "routing_distribution": defaultdict(int)
        }
        
        # Caching
        self.decision_cache: Dict[str, DecisionResult] = {}
        self.cache_ttl = timedelta(minutes=config.get("cache_ttl_minutes", 5))
        
        # Synchronization
        self._lock = threading.RLock()
        
        # Round-robin counters
        self._round_robin_counters: Dict[str, int] = defaultdict(int)
        
        self.logger.info("DecisionEngine initialized successfully")
    
    def add_rule(self, rule: DecisionRule) -> bool:
        """Add a decision rule
        
        Args:
            rule: Decision rule to add
            
        Returns:
            bool: Success status
        """
        
        try:
            with self._lock:
                # Validate rule
                if not self._validate_rule(rule):
                    return False
                
                # Store rule
                self.rules[rule.id] = rule
                
                # Initialize performance tracking
                self.rule_performance[rule.id] = {
                    "execution_count": 0,
                    "success_count": 0,
                    "failure_count": 0,
                    "average_execution_time": 0.0,
                    "last_executed": None,
                    "hit_rate": 0.0
                }
            
            self.logger.info(f"Added decision rule: {rule.name} ({rule.id})")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to add rule {rule.id}: {str(e)}")
            return False
    
    def remove_rule(self, rule_id: str) -> bool:
        """Remove a decision rule
        
        Args:
            rule_id: Rule ID to remove
            
        Returns:
            bool: Success status
        """
        
        try:
            with self._lock:
                if rule_id in self.rules:
                    del self.rules[rule_id]
                    
                    # Clean up performance tracking
                    self.rule_performance.pop(rule_id, None)
                    
                    # Remove from rule groups
                    for group_name, rule_ids in self.rule_groups.items():
                        if rule_id in rule_ids:
                            rule_ids.remove(rule_id)
                    
                    self.logger.info(f"Removed decision rule: {rule_id}")
                    return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"Failed to remove rule {rule_id}: {str(e)}")
            return False
    
    def add_rule_group(self, group_name: str, rule_ids: List[str]) -> bool:
        """Add a group of rules
        
        Args:
            group_name: Group name
            rule_ids: List of rule IDs
            
        Returns:
            bool: Success status
        """
        
        try:
            with self._lock:
                # Validate that all rules exist
                for rule_id in rule_ids:
                    if rule_id not in self.rules:
                        self.logger.error(f"Rule {rule_id} not found for group {group_name}")
                        return False
                
                self.rule_groups[group_name] = rule_ids.copy()
            
            self.logger.info(f"Added rule group: {group_name} with {len(rule_ids)} rules")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to add rule group {group_name}: {str(e)}")
            return False
    
    async def make_decision(
        self,
        context: DecisionContext,
        rule_group: Optional[str] = None,
        routing_strategy: RoutingStrategy = RoutingStrategy.FIRST_MATCH,
        use_cache: bool = True
    ) -> DecisionResult:
        """Make a decision based on context and rules
        
        Args:
            context: Decision context
            rule_group: Optional rule group to evaluate
            routing_strategy: Strategy for selecting from multiple matches
            use_cache: Whether to use cached results
            
        Returns:
            DecisionResult: Decision result
        """
        
        start_time = datetime.utcnow()
        decision_id = str(uuid.uuid4())
        
        try:
            # Check cache first
            if use_cache:
                cached_result = self._get_cached_decision(context)
                if cached_result:
                    self.logger.debug(f"Using cached decision for context {context.context_id}")
                    return cached_result
            
            # Get rules to evaluate
            rules_to_evaluate = self._get_rules_for_evaluation(rule_group)
            
            # Evaluate rules
            matched_rules = []
            rule_scores = {}
            debug_info = {}
            
            for rule in rules_to_evaluate:
                if not self._is_rule_applicable(rule, context):
                    continue
                
                rule_start_time = datetime.utcnow()
                
                try:
                    # Evaluate rule conditions
                    if rule.custom_evaluator:
                        # Use custom evaluator
                        match_result = await self._evaluate_custom_rule(rule, context)
                        confidence = 0.8  # Default confidence for custom evaluators
                        rule_debug = {"custom_evaluator": True}
                    elif rule.condition_group:
                        # Use condition group evaluator
                        match_result, confidence, rule_debug = self.condition_evaluator.evaluate_condition_group(
                            rule.condition_group, context
                        )
                    else:
                        # No conditions - always matches
                        match_result = True
                        confidence = 1.0
                        rule_debug = {"no_conditions": True}
                    
                    # Calculate rule score
                    rule_score = confidence * rule.weight
                    rule_scores[rule.id] = rule_score
                    
                    # Store debug info
                    debug_info[rule.id] = {
                        "match_result": match_result,
                        "confidence": confidence,
                        "weight": rule.weight,
                        "score": rule_score,
                        "evaluation_details": rule_debug
                    }
                    
                    if match_result:
                        matched_rules.append(rule)
                    
                    # Update rule performance
                    rule_execution_time = (datetime.utcnow() - rule_start_time).total_seconds()
                    await self._update_rule_performance(rule.id, True, rule_execution_time)
                    
                except Exception as e:
                    self.logger.error(f"Rule evaluation failed for {rule.id}: {str(e)}")
                    rule_execution_time = (datetime.utcnow() - rule_start_time).total_seconds()
                    await self._update_rule_performance(rule.id, False, rule_execution_time)
                    
                    debug_info[rule.id] = {
                        "error": str(e),
                        "match_result": False,
                        "confidence": 0.0,
                        "score": 0.0
                    }
            
            # Apply routing strategy
            selected_action, action_config, evaluation_score = await self._apply_routing_strategy(
                matched_rules, routing_strategy, rule_scores, context
            )
            
            # Calculate overall confidence
            confidence_score = self._calculate_overall_confidence(matched_rules, rule_scores)
            
            # Create decision result
            execution_time = datetime.utcnow() - start_time
            
            result = DecisionResult(
                decision_id=decision_id,
                context_id=context.context_id,
                matched_rules=[rule.id for rule in matched_rules],
                selected_action=selected_action,
                action_config=action_config,
                evaluation_score=evaluation_score,
                confidence_score=confidence_score,
                rule_scores=rule_scores,
                execution_time=execution_time,
                evaluated_rules=len(rules_to_evaluate),
                matched_conditions=len(matched_rules),
                debug_info=debug_info
            )
            
            # Generate reasoning
            result.reasoning = self._generate_reasoning(matched_rules, rule_scores, routing_strategy)
            
            # Generate alternative actions
            result.alternative_actions = self._generate_alternatives(matched_rules, selected_action)
            
            # Cache result
            if use_cache:
                self._cache_decision(context, result)
            
            # Store in history
            with self._lock:
                self.decision_history.append(result)
                
                # Limit history size
                max_history = self.config.get("max_decision_history", 10000)
                if len(self.decision_history) > max_history:
                    self.decision_history = self.decision_history[-max_history:]
            
            # Update metrics
            await self._update_metrics(result)
            
            self.logger.info(
                f"Decision made: {len(matched_rules)} rules matched, "
                f"selected action: {selected_action}, "
                f"confidence: {confidence_score:.2f}, "
                f"execution time: {execution_time.total_seconds():.3f}s"
            )
            
            return result
            
        except Exception as e:
            self.logger.error(f"Decision making failed: {str(e)}")
            
            # Return error result
            execution_time = datetime.utcnow() - start_time
            
            return DecisionResult(
                decision_id=decision_id,
                context_id=context.context_id,
                execution_time=execution_time,
                debug_info={"error": str(e)}
            )
    
    async def evaluate_rule(
        self,
        rule_id: str,
        context: DecisionContext
    ) -> Tuple[bool, float, Dict[str, Any]]:
        """Evaluate a specific rule
        
        Args:
            rule_id: Rule ID to evaluate
            context: Decision context
            
        Returns:
            Tuple[bool, float, Dict[str, Any]]: (match_result, confidence, debug_info)
        """
        
        try:
            rule = self.rules.get(rule_id)
            if not rule:
                return False, 0.0, {"error": "Rule not found"}
            
            if not self._is_rule_applicable(rule, context):
                return False, 0.0, {"error": "Rule not applicable"}
            
            if rule.custom_evaluator:
                match_result = await self._evaluate_custom_rule(rule, context)
                confidence = 0.8
                debug_info = {"custom_evaluator": True}
            elif rule.condition_group:
                match_result, confidence, debug_info = self.condition_evaluator.evaluate_condition_group(
                    rule.condition_group, context
                )
            else:
                match_result = True
                confidence = 1.0
                debug_info = {"no_conditions": True}
            
            return match_result, confidence, debug_info
            
        except Exception as e:
            self.logger.error(f"Rule evaluation failed for {rule_id}: {str(e)}")
            return False, 0.0, {"error": str(e)}
    
    def _validate_rule(self, rule: DecisionRule) -> bool:
        """Validate rule configuration"""
        
        if not rule.id or not rule.name:
            self.logger.error("Rule must have ID and name")
            return False
        
        if rule.id in self.rules:
            self.logger.error(f"Rule with ID {rule.id} already exists")
            return False
        
        # Validate temporal constraints
        if rule.valid_from and rule.valid_until:
            if rule.valid_from >= rule.valid_until:
                self.logger.error("Rule valid_from must be before valid_until")
                return False
        
        return True
    
    def _is_rule_applicable(self, rule: DecisionRule, context: DecisionContext) -> bool:
        """Check if rule is applicable to context"""
        
        # Check if rule is enabled
        if not rule.enabled:
            return False
        
        # Check temporal constraints
        current_time = datetime.utcnow()
        
        if rule.valid_from and current_time < rule.valid_from:
            return False
        
        if rule.valid_until and current_time > rule.valid_until:
            return False
        
        # Check required context
        for required_field in rule.required_context:
            if not self._has_context_field(context, required_field):
                return False
        
        # Check context filters
        for filter_field, filter_value in rule.context_filters.items():
            context_value = self.condition_evaluator._extract_field_value(filter_field, context)
            if context_value != filter_value:
                return False
        
        return True
    
    def _has_context_field(self, context: DecisionContext, field_path: str) -> bool:
        """Check if context has required field"""
        
        try:
            value = self.condition_evaluator._extract_field_value(field_path, context)
            return value is not None
        except:
            return False
    
    def _get_rules_for_evaluation(self, rule_group: Optional[str]) -> List[DecisionRule]:
        """Get rules to evaluate based on group filter"""
        
        with self._lock:
            if rule_group and rule_group in self.rule_groups:
                rule_ids = self.rule_groups[rule_group]
                return [self.rules[rule_id] for rule_id in rule_ids if rule_id in self.rules]
            else:
                return list(self.rules.values())
    
    async def _evaluate_custom_rule(self, rule: DecisionRule, context: DecisionContext) -> bool:
        """Evaluate rule with custom evaluator"""
        
        try:
            if asyncio.iscoroutinefunction(rule.custom_evaluator):
                return await rule.custom_evaluator(context, rule.action_config)
            else:
                return rule.custom_evaluator(context, rule.action_config)
        except Exception as e:
            self.logger.error(f"Custom evaluator failed for rule {rule.id}: {str(e)}")
            return False
    
    async def _apply_routing_strategy(
        self,
        matched_rules: List[DecisionRule],
        strategy: RoutingStrategy,
        rule_scores: Dict[str, float],
        context: DecisionContext
    ) -> Tuple[Optional[str], Dict[str, Any], float]:
        """Apply routing strategy to select action"""
        
        if not matched_rules:
            return None, {}, 0.0
        
        strategy_func = self.routing_strategies.get(strategy)
        if not strategy_func:
            self.logger.error(f"Unknown routing strategy: {strategy}")
            return None, {}, 0.0
        
        return await strategy_func(matched_rules, rule_scores, context)
    
    async def _route_first_match(
        self,
        matched_rules: List[DecisionRule],
        rule_scores: Dict[str, float],
        context: DecisionContext
    ) -> Tuple[Optional[str], Dict[str, Any], float]:
        """Select first matching rule"""
        
        # Sort by priority (higher first)
        sorted_rules = sorted(matched_rules, key=lambda r: r.priority, reverse=True)
        
        selected_rule = sorted_rules[0]
        action = selected_rule.action_config.get("action", selected_rule.action_type)
        score = rule_scores.get(selected_rule.id, 0.0)
        
        return action, selected_rule.action_config, score
    
    async def _route_best_match(
        self,
        matched_rules: List[DecisionRule],
        rule_scores: Dict[str, float],
        context: DecisionContext
    ) -> Tuple[Optional[str], Dict[str, Any], float]:
        """Select rule with highest score"""
        
        best_rule = max(matched_rules, key=lambda r: rule_scores.get(r.id, 0.0))
        action = best_rule.action_config.get("action", best_rule.action_type)
        score = rule_scores.get(best_rule.id, 0.0)
        
        return action, best_rule.action_config, score
    
    async def _route_all_matches(
        self,
        matched_rules: List[DecisionRule],
        rule_scores: Dict[str, float],
        context: DecisionContext
    ) -> Tuple[Optional[str], Dict[str, Any], float]:
        """Execute all matching rules"""
        
        actions = []
        configs = []
        total_score = 0.0
        
        for rule in matched_rules:
            action = rule.action_config.get("action", rule.action_type)
            actions.append(action)
            configs.append(rule.action_config)
            total_score += rule_scores.get(rule.id, 0.0)
        
        combined_config = {
            "actions": actions,
            "configs": configs,
            "execution_mode": "parallel"
        }
        
        return "multi_action", combined_config, total_score / len(matched_rules)
    
    async def _route_weighted_random(
        self,
        matched_rules: List[DecisionRule],
        rule_scores: Dict[str, float],
        context: DecisionContext
    ) -> Tuple[Optional[str], Dict[str, Any], float]:
        """Select rule using weighted random selection"""
        
        import random
        
        # Create weighted list
        weights = [rule_scores.get(rule.id, 0.0) for rule in matched_rules]
        total_weight = sum(weights)
        
        if total_weight == 0:
            # Fallback to uniform random
            selected_rule = random.choice(matched_rules)
        else:
            # Weighted random selection
            random_value = random.uniform(0, total_weight)
            cumulative_weight = 0
            selected_rule = matched_rules[0]
            
            for rule, weight in zip(matched_rules, weights):
                cumulative_weight += weight
                if random_value <= cumulative_weight:
                    selected_rule = rule
                    break
        
        action = selected_rule.action_config.get("action", selected_rule.action_type)
        score = rule_scores.get(selected_rule.id, 0.0)
        
        return action, selected_rule.action_config, score
    
    async def _route_round_robin(
        self,
        matched_rules: List[DecisionRule],
        rule_scores: Dict[str, float],
        context: DecisionContext
    ) -> Tuple[Optional[str], Dict[str, Any], float]:
        """Select rule using round-robin"""
        
        # Sort rules by ID for consistent ordering
        sorted_rules = sorted(matched_rules, key=lambda r: r.id)
        
        # Get round-robin key (could be based on context)
        rr_key = context.workflow_id or "default"
        
        # Select next rule in round-robin fashion
        current_index = self._round_robin_counters[rr_key] % len(sorted_rules)
        selected_rule = sorted_rules[current_index]
        
        # Update counter
        self._round_robin_counters[rr_key] += 1
        
        action = selected_rule.action_config.get("action", selected_rule.action_type)
        score = rule_scores.get(selected_rule.id, 0.0)
        
        return action, selected_rule.action_config, score
    
    async def _route_load_balanced(
        self,
        matched_rules: List[DecisionRule],
        rule_scores: Dict[str, float],
        context: DecisionContext
    ) -> Tuple[Optional[str], Dict[str, Any], float]:
        """Select rule based on load balancing"""
        
        # Select rule with lowest execution count
        selected_rule = min(matched_rules, key=lambda r: r.execution_count)
        
        action = selected_rule.action_config.get("action", selected_rule.action_type)
        score = rule_scores.get(selected_rule.id, 0.0)
        
        return action, selected_rule.action_config, score
    
    async def _route_priority_based(
        self,
        matched_rules: List[DecisionRule],
        rule_scores: Dict[str, float],
        context: DecisionContext
    ) -> Tuple[Optional[str], Dict[str, Any], float]:
        """Select rule based on priority and score"""
        
        # Sort by priority first, then by score
        sorted_rules = sorted(
            matched_rules,
            key=lambda r: (r.priority, rule_scores.get(r.id, 0.0)),
            reverse=True
        )
        
        selected_rule = sorted_rules[0]
        action = selected_rule.action_config.get("action", selected_rule.action_type)
        score = rule_scores.get(selected_rule.id, 0.0)
        
        return action, selected_rule.action_config, score
    
    def _calculate_overall_confidence(self, matched_rules: List[DecisionRule], rule_scores: Dict[str, float]) -> float:
        """Calculate overall confidence score"""
        
        if not matched_rules:
            return 0.0
        
        # Use weighted average of rule scores
        total_weight = sum(rule.weight for rule in matched_rules)
        if total_weight == 0:
            return 0.0
        
        weighted_score = sum(
            rule_scores.get(rule.id, 0.0) * rule.weight
            for rule in matched_rules
        )
        
        return min(1.0, weighted_score / total_weight)
    
    def _generate_reasoning(self, matched_rules: List[DecisionRule], rule_scores: Dict[str, float], strategy: RoutingStrategy) -> List[str]:
        """Generate human-readable reasoning for decision"""
        
        reasoning = []
        
        if not matched_rules:
            reasoning.append("No rules matched the given context.")
            return reasoning
        
        reasoning.append(f"Evaluated {len(matched_rules)} matching rule(s):")
        
        for rule in matched_rules:
            score = rule_scores.get(rule.id, 0.0)
            reasoning.append(
                f"- {rule.name} (priority: {rule.priority}, score: {score:.2f})"
            )
        
        reasoning.append(f"Applied routing strategy: {strategy}")
        
        return reasoning
    
    def _generate_alternatives(self, matched_rules: List[DecisionRule], selected_action: Optional[str]) -> List[Dict[str, Any]]:
        """Generate alternative actions"""
        
        alternatives = []
        
        for rule in matched_rules:
            action = rule.action_config.get("action", rule.action_type)
            if action != selected_action:
                alternatives.append({
                    "action": action,
                    "rule_id": rule.id,
                    "rule_name": rule.name,
                    "config": rule.action_config
                })
        
        return alternatives
    
    async def _update_rule_performance(self, rule_id: str, success: bool, execution_time: float):
        """Update rule performance metrics"""
        
        with self._lock:
            rule = self.rules.get(rule_id)
            if not rule:
                return
            
            perf = self.rule_performance[rule_id]
            
            # Update counters
            perf["execution_count"] += 1
            rule.execution_count += 1
            
            if success:
                perf["success_count"] += 1
                rule.success_count += 1
            else:
                perf["failure_count"] += 1
                rule.failure_count += 1
            
            # Update execution time
            current_avg = perf["average_execution_time"]
            count = perf["execution_count"]
            perf["average_execution_time"] = ((current_avg * (count - 1)) + execution_time) / count
            rule.average_execution_time = perf["average_execution_time"]
            
            # Update hit rate
            perf["hit_rate"] = perf["success_count"] / perf["execution_count"]
            perf["last_executed"] = datetime.utcnow()
    
    async def _update_metrics(self, result: DecisionResult):
        """Update decision engine metrics"""
        
        with self._lock:
            self.metrics["total_decisions"] += 1
            
            if result.selected_action:
                self.metrics["successful_decisions"] += 1
                self.metrics["routing_distribution"][result.selected_action] += 1
            else:
                self.metrics["failed_decisions"] += 1
            
            # Update average decision time
            if result.execution_time:
                current_avg = self.metrics["average_decision_time"]
                total_decisions = self.metrics["total_decisions"]
                execution_seconds = result.execution_time.total_seconds()
                
                self.metrics["average_decision_time"] = (
                    (current_avg * (total_decisions - 1)) + execution_seconds
                ) / total_decisions
            
            # Update rule hit rates
            for rule_id in result.matched_rules:
                if rule_id in self.rule_performance:
                    self.metrics["rule_hit_rates"][rule_id] = self.rule_performance[rule_id]["hit_rate"]
    
    def _get_cached_decision(self, context: DecisionContext) -> Optional[DecisionResult]:
        """Get cached decision result"""
        
        # Create cache key from context
        cache_key = self._create_cache_key(context)
        
        cached_result = self.decision_cache.get(cache_key)
        if cached_result:
            # Check if cache is still valid
            cache_age = datetime.utcnow() - cached_result.debug_info.get("cached_at", datetime.utcnow())
            if cache_age <= self.cache_ttl:
                return cached_result
            else:
                # Remove expired cache entry
                del self.decision_cache[cache_key]
        
        return None
    
    def _cache_decision(self, context: DecisionContext, result: DecisionResult):
        """Cache decision result"""
        
        cache_key = self._create_cache_key(context)
        
        # Add cache timestamp
        result.debug_info["cached_at"] = datetime.utcnow()
        
        self.decision_cache[cache_key] = result
        
        # Limit cache size
        max_cache_size = self.config.get("max_cache_size", 1000)
        if len(self.decision_cache) > max_cache_size:
            # Remove oldest entries
            sorted_items = sorted(
                self.decision_cache.items(),
                key=lambda x: x[1].debug_info.get("cached_at", datetime.min)
            )
            
            # Keep only the most recent entries
            self.decision_cache = dict(sorted_items[-max_cache_size:])
    
    def _create_cache_key(self, context: DecisionContext) -> str:
        """Create cache key from context"""
        
        # Use a subset of context data for caching
        cache_data = {
            "data": context.data,
            "workflow_id": context.workflow_id,
            "agent_id": context.agent_id,
            "current_state": context.current_state
        }
        
        # Create hash of cache data
        import hashlib
        cache_str = json.dumps(cache_data, sort_keys=True, default=str)
        return hashlib.md5(cache_str.encode()).hexdigest()
    
    def get_decision_history(
        self,
        limit: Optional[int] = None,
        context_id: Optional[str] = None,
        rule_id: Optional[str] = None
    ) -> List[DecisionResult]:
        """Get decision history
        
        Args:
            limit: Maximum number of results
            context_id: Filter by context ID
            rule_id: Filter by rule ID
            
        Returns:
            List[DecisionResult]: Filtered decision history
        """
        
        with self._lock:
            history = self.decision_history.copy()
        
        # Apply filters
        if context_id:
            history = [r for r in history if r.context_id == context_id]
        
        if rule_id:
            history = [r for r in history if rule_id in r.matched_rules]
        
        # Apply limit
        if limit:
            history = history[-limit:]
        
        return history
    
    def get_rule_performance(self, rule_id: Optional[str] = None) -> Dict[str, Any]:
        """Get rule performance metrics
        
        Args:
            rule_id: Optional specific rule ID
            
        Returns:
            Dict[str, Any]: Performance metrics
        """
        
        with self._lock:
            if rule_id:
                return self.rule_performance.get(rule_id, {}).copy()
            else:
                return {k: v.copy() for k, v in self.rule_performance.items()}
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get decision engine metrics
        
        Returns:
            Dict[str, Any]: Engine metrics
        """
        
        with self._lock:
            return {
                **self.metrics,
                "active_rules": len(self.rules),
                "rule_groups": len(self.rule_groups),
                "cached_decisions": len(self.decision_cache),
                "decision_history_size": len(self.decision_history)
            }
    
    def clear_cache(self):
        """Clear decision cache"""
        
        with self._lock:
            self.decision_cache.clear()
        
        self.logger.info("Decision cache cleared")
    
    def reset_metrics(self):
        """Reset performance metrics"""
        
        with self._lock:
            self.metrics = {
                "total_decisions": 0,
                "successful_decisions": 0,
                "failed_decisions": 0,
                "average_decision_time": 0.0,
                "rule_hit_rates": {},
                "routing_distribution": defaultdict(int)
            }
            
            # Reset rule performance
            for rule_id in self.rule_performance:
                self.rule_performance[rule_id] = {
                    "execution_count": 0,
                    "success_count": 0,
                    "failure_count": 0,
                    "average_execution_time": 0.0,
                    "last_executed": None,
                    "hit_rate": 0.0
                }
            
            # Reset rule counters
            for rule in self.rules.values():
                rule.execution_count = 0
                rule.success_count = 0
                rule.failure_count = 0
                rule.average_execution_time = 0.0
        
        self.logger.info("Decision engine metrics reset")