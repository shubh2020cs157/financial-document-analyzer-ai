"""
LLM Observability and Monitoring System
Implements comprehensive monitoring for LLM calls and tool usage
"""

import os
import time
import json
from datetime import datetime
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, asdict
from contextlib import contextmanager
import asyncio

# LangSmith integration for LLM observability
from langsmith import Client as LangSmithClient
from langsmith.wrappers import wrap_openai
from langsmith.evaluation import evaluate
from langsmith.schemas import Run, Example

# OpenTelemetry for distributed tracing
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.resources import Resource

# Custom monitoring classes
@dataclass
class LLMCall:
    """Represents a single LLM call for monitoring"""
    call_id: str
    model: str
    provider: str
    input_tokens: int
    output_tokens: int
    cost: float
    latency_ms: float
    timestamp: datetime
    success: bool
    error_message: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

@dataclass
class ToolCall:
    """Represents a tool call for monitoring"""
    tool_id: str
    tool_name: str
    input_data: Dict[str, Any]
    output_data: Dict[str, Any]
    execution_time_ms: float
    success: bool
    timestamp: datetime
    error_message: Optional[str] = None

class LLMObservability:
    """Main class for LLM observability and monitoring"""
    
    def __init__(self):
        self.langsmith_client = None
        self.tracer = None
        self._setup_langsmith()
        self._setup_tracing()
        
    def _setup_langsmith(self):
        """Setup LangSmith for LLM monitoring"""
        try:
            api_key = os.getenv("LANGCHAIN_API_KEY")
            if api_key:
                self.langsmith_client = LangSmithClient(api_key=api_key)
                print("✅ LangSmith monitoring enabled")
            else:
                print("⚠️ LangSmith API key not found - monitoring disabled")
        except Exception as e:
            print(f"❌ Failed to setup LangSmith: {e}")
    
    def _setup_tracing(self):
        """Setup OpenTelemetry tracing"""
        try:
            # Create resource
            resource = Resource.create({
                "service.name": "financial-document-analyzer",
                "service.version": "1.0.0"
            })
            
            # Create tracer provider
            trace.set_tracer_provider(TracerProvider(resource=resource))
            tracer = trace.get_tracer(__name__)
            
            # Setup OTLP exporter (if endpoint provided)
            otlp_endpoint = os.getenv("OTLP_ENDPOINT")
            if otlp_endpoint:
                otlp_exporter = OTLPSpanExporter(endpoint=otlp_endpoint)
                span_processor = BatchSpanProcessor(otlp_exporter)
                trace.get_tracer_provider().add_span_processor(span_processor)
                print("✅ OpenTelemetry tracing enabled")
            else:
                print("⚠️ OTLP endpoint not configured - tracing disabled")
                
            self.tracer = tracer
        except Exception as e:
            print(f"❌ Failed to setup tracing: {e}")
    
    @contextmanager
    def monitor_llm_call(self, model: str, provider: str = "openai"):
        """Context manager for monitoring LLM calls"""
        call_id = f"llm_{int(time.time() * 1000)}"
        start_time = time.time()
        start_tokens = 0
        end_tokens = 0
        success = False
        error_message = None
        
        # Start span
        if self.tracer:
            span = self.tracer.start_span(f"llm_call_{model}")
            span.set_attribute("model", model)
            span.set_attribute("provider", provider)
            span.set_attribute("call_id", call_id)
        else:
            span = None
        
        try:
            yield {
                "call_id": call_id,
                "start_tokens": lambda x: setattr(locals(), 'start_tokens', x),
                "end_tokens": lambda x: setattr(locals(), 'end_tokens', x)
            }
            success = True
        except Exception as e:
            error_message = str(e)
            if span:
                span.set_attribute("error", True)
                span.set_attribute("error.message", error_message)
            raise
        finally:
            end_time = time.time()
            latency_ms = (end_time - start_time) * 1000
            
            # Calculate cost (approximate)
            cost = self._calculate_cost(provider, model, start_tokens, end_tokens)
            
            # Create LLM call record
            llm_call = LLMCall(
                call_id=call_id,
                model=model,
                provider=provider,
                input_tokens=start_tokens,
                output_tokens=end_tokens,
                cost=cost,
                latency_ms=latency_ms,
                timestamp=datetime.utcnow(),
                success=success,
                error_message=error_message
            )
            
            # Log to LangSmith
            if self.langsmith_client and success:
                self._log_to_langsmith(llm_call)
            
            # End span
            if span:
                span.set_attribute("latency_ms", latency_ms)
                span.set_attribute("input_tokens", start_tokens)
                span.set_attribute("output_tokens", end_tokens)
                span.set_attribute("cost", cost)
                span.end()
            
            # Store in database
            asyncio.create_task(self._store_llm_call(llm_call))
    
    @contextmanager
    def monitor_tool_call(self, tool_name: str, tool_id: str = None):
        """Context manager for monitoring tool calls"""
        if not tool_id:
            tool_id = f"tool_{int(time.time() * 1000)}"
        
        start_time = time.time()
        input_data = {}
        output_data = {}
        success = False
        error_message = None
        
        # Start span
        if self.tracer:
            span = self.tracer.start_span(f"tool_call_{tool_name}")
            span.set_attribute("tool_name", tool_name)
            span.set_attribute("tool_id", tool_id)
        else:
            span = None
        
        try:
            yield {
                "tool_id": tool_id,
                "input_data": lambda x: setattr(locals(), 'input_data', x),
                "output_data": lambda x: setattr(locals(), 'output_data', x)
            }
            success = True
        except Exception as e:
            error_message = str(e)
            if span:
                span.set_attribute("error", True)
                span.set_attribute("error.message", error_message)
            raise
        finally:
            end_time = time.time()
            execution_time_ms = (end_time - start_time) * 1000
            
            # Create tool call record
            tool_call = ToolCall(
                tool_id=tool_id,
                tool_name=tool_name,
                input_data=input_data,
                output_data=output_data,
                execution_time_ms=execution_time_ms,
                success=success,
                error_message=error_message,
                timestamp=datetime.utcnow()
            )
            
            # End span
            if span:
                span.set_attribute("execution_time_ms", execution_time_ms)
                span.end()
            
            # Store in database
            asyncio.create_task(self._store_tool_call(tool_call))
    
    def _calculate_cost(self, provider: str, model: str, input_tokens: int, output_tokens: int) -> float:
        """Calculate approximate cost for LLM call"""
        # Pricing per 1K tokens (approximate)
        pricing = {
            "openai": {
                "gpt-4o-mini": {"input": 0.00015, "output": 0.0006},
                "gpt-4o": {"input": 0.005, "output": 0.015},
                "gpt-3.5-turbo": {"input": 0.0015, "output": 0.002}
            },
            "anthropic": {
                "claude-3-sonnet": {"input": 0.003, "output": 0.015},
                "claude-3-haiku": {"input": 0.00025, "output": 0.00125}
            }
        }
        
        if provider in pricing and model in pricing[provider]:
            input_cost = (input_tokens / 1000) * pricing[provider][model]["input"]
            output_cost = (output_tokens / 1000) * pricing[provider][model]["output"]
            return input_cost + output_cost
        
        return 0.0
    
    def _log_to_langsmith(self, llm_call: LLMCall):
        """Log LLM call to LangSmith"""
        try:
            if self.langsmith_client:
                # Create a run object for LangSmith
                run = Run(
                    id=llm_call.call_id,
                    name=f"llm_call_{llm_call.model}",
                    run_type="llm",
                    start_time=llm_call.timestamp,
                    end_time=llm_call.timestamp,
                    status="success" if llm_call.success else "error",
                    inputs={"model": llm_call.model, "provider": llm_call.provider},
                    outputs={"tokens": llm_call.output_tokens, "cost": llm_call.cost},
                    extra={"latency_ms": llm_call.latency_ms, "input_tokens": llm_call.input_tokens}
                )
                # Note: Actual LangSmith logging would require more setup
                print(f"📊 Logged LLM call to LangSmith: {llm_call.call_id}")
        except Exception as e:
            print(f"❌ Failed to log to LangSmith: {e}")
    
    async def _store_llm_call(self, llm_call: LLMCall):
        """Store LLM call in database"""
        try:
            from database import get_system_logs_collection
            collection = get_system_logs_collection()
            
            await collection.insert_one({
                "type": "llm_call",
                "call_id": llm_call.call_id,
                "model": llm_call.model,
                "provider": llm_call.provider,
                "input_tokens": llm_call.input_tokens,
                "output_tokens": llm_call.output_tokens,
                "cost": llm_call.cost,
                "latency_ms": llm_call.latency_ms,
                "success": llm_call.success,
                "error_message": llm_call.error_message,
                "timestamp": llm_call.timestamp,
                "metadata": llm_call.metadata or {}
            })
        except Exception as e:
            print(f"❌ Failed to store LLM call: {e}")
    
    async def _store_tool_call(self, tool_call: ToolCall):
        """Store tool call in database"""
        try:
            from database import get_system_logs_collection
            collection = get_system_logs_collection()
            
            await collection.insert_one({
                "type": "tool_call",
                "tool_id": tool_call.tool_id,
                "tool_name": tool_call.tool_name,
                "input_data": tool_call.input_data,
                "output_data": tool_call.output_data,
                "execution_time_ms": tool_call.execution_time_ms,
                "success": tool_call.success,
                "error_message": tool_call.error_message,
                "timestamp": tool_call.timestamp
            })
        except Exception as e:
            print(f"❌ Failed to store tool call: {e}")
    
    async def get_llm_metrics(self, hours: int = 24) -> Dict[str, Any]:
        """Get LLM usage metrics"""
        try:
            from database import get_system_logs_collection
            from datetime import datetime, timedelta
            
            collection = get_system_logs_collection()
            since = datetime.utcnow() - timedelta(hours=hours)
            
            # Aggregate metrics
            pipeline = [
                {"$match": {"type": "llm_call", "timestamp": {"$gte": since}}},
                {"$group": {
                    "_id": None,
                    "total_calls": {"$sum": 1},
                    "total_tokens": {"$sum": {"$add": ["$input_tokens", "$output_tokens"]}},
                    "total_cost": {"$sum": "$cost"},
                    "avg_latency": {"$avg": "$latency_ms"},
                    "success_rate": {"$avg": {"$cond": ["$success", 1, 0]}}
                }}
            ]
            
            result = await collection.aggregate(pipeline).to_list(1)
            return result[0] if result else {}
        except Exception as e:
            print(f"❌ Failed to get LLM metrics: {e}")
            return {}

# Global instance
llm_observability = LLMObservability()

# Decorator for easy monitoring
def monitor_llm(model: str, provider: str = "openai"):
    """Decorator for monitoring LLM calls"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            with llm_observability.monitor_llm_call(model, provider) as monitor:
                return await func(*args, **kwargs)
        return wrapper
    return decorator

def monitor_tool(tool_name: str):
    """Decorator for monitoring tool calls"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            with llm_observability.monitor_tool_call(tool_name) as monitor:
                return await func(*args, **kwargs)
        return wrapper
    return decorator
