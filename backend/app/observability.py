from prometheus_client import Counter

REQUEST_COUNTER = Counter("agentcanary_http_requests_total", "HTTP requests observed by AgentCanary", ["method", "status"])
HTTP_ERROR_COUNTER = Counter("agentcanary_http_errors_total", "HTTP responses with server-error status codes", ["method", "status"])
EVENT_COUNTER = Counter("agentcanary_research_events_total", "Sanitized research events recorded by type", ["event_type"])
ALERT_COUNTER = Counter("agentcanary_alerts_total", "Experimental behavioral alerts generated", ["severity"])
DB_ERROR_COUNTER = Counter("agentcanary_database_errors_total", "Database health-check failures observed by AgentCanary")
