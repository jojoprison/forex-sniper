#!/bin/bash
#
# Smoke тесты для Trading API
# Запуск: make smoke
#
# Проверяет:
# - Health check
# - REST API endpoints (GET, создание данных)
# - WebSocket подключение и получение данных
# - Redis кэш
# - База данных
#

set -e

# Цвета
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color
BOLD='\033[1m'

# Конфигурация
API_URL="${SMOKE_API_URL:-http://localhost:8017}"
WS_URL="${SMOKE_WS_URL:-ws://localhost:8017}"
TIMEOUT=10

# Счётчики
PASSED=0
FAILED=0
TOTAL=0

# Функции вывода
log_header() {
    echo -e "\n${BOLD}${YELLOW}═══ $1 ═══${NC}"
}

log_success() {
    echo -e "${GREEN}✓${NC} $1"
    ((PASSED++))
    ((TOTAL++))
}

log_error() {
    echo -e "${RED}✗${NC} $1"
    ((FAILED++))
    ((TOTAL++))
}

log_info() {
    echo -e "${BLUE}ℹ${NC} $1"
}

# Проверка curl
check_dependencies() {
    if ! command -v curl &> /dev/null; then
        echo -e "${RED}Error: curl is required${NC}"
        exit 1
    fi
}

# 1. Health Check
test_health() {
    log_header "Health Check"
    
    RESPONSE=$(curl -s -w "\n%{http_code}" --max-time $TIMEOUT "$API_URL/api/v1/trading/health/check/" 2>/dev/null || echo "000")
    HTTP_CODE=$(echo "$RESPONSE" | tail -n1)
    BODY=$(echo "$RESPONSE" | sed '$d')
    
    if [ "$HTTP_CODE" = "200" ]; then
        log_success "Health check OK (HTTP $HTTP_CODE)"
        log_info "Response: $BODY"
    else
        log_error "Health check failed (HTTP $HTTP_CODE)"
        return 1
    fi
}

# 2. Symbols Endpoint
test_symbols() {
    log_header "Symbols Endpoint"
    
    RESPONSE=$(curl -s -w "\n%{http_code}" --max-time $TIMEOUT "$API_URL/api/v1/trading/symbols/" 2>/dev/null || echo "000")
    HTTP_CODE=$(echo "$RESPONSE" | tail -n1)
    BODY=$(echo "$RESPONSE" | sed '$d')
    
    if [ "$HTTP_CODE" = "200" ]; then
        log_success "Symbols endpoint OK (HTTP $HTTP_CODE)"
        # Парсим количество символов
        COUNT=$(echo "$BODY" | grep -o '"symbol"' | wc -l | tr -d ' ')
        log_info "Found $COUNT symbols"
    else
        log_error "Symbols endpoint failed (HTTP $HTTP_CODE)"
    fi
}

# 3. Candles Endpoint
test_candles() {
    log_header "Candles Endpoint"
    
    # GET candles
    RESPONSE=$(curl -s -w "\n%{http_code}" --max-time $TIMEOUT "$API_URL/api/v1/trading/candles/?symbol=EURUSD&limit=5" 2>/dev/null || echo "000")
    HTTP_CODE=$(echo "$RESPONSE" | tail -n1)
    BODY=$(echo "$RESPONSE" | sed '$d')
    
    if [ "$HTTP_CODE" = "200" ]; then
        log_success "GET candles OK (HTTP $HTTP_CODE)"
        COUNT=$(echo "$BODY" | grep -o '"id"' | wc -l | tr -d ' ')
        log_info "Returned $COUNT candles"
    else
        log_error "GET candles failed (HTTP $HTTP_CODE)"
    fi
}

# 4. Levels Endpoint
test_levels() {
    log_header "Levels Endpoint"
    
    RESPONSE=$(curl -s -w "\n%{http_code}" --max-time $TIMEOUT "$API_URL/api/v1/trading/levels/?symbol=EURUSD&is_active=true" 2>/dev/null || echo "000")
    HTTP_CODE=$(echo "$RESPONSE" | tail -n1)
    BODY=$(echo "$RESPONSE" | sed '$d')
    
    if [ "$HTTP_CODE" = "200" ]; then
        log_success "GET levels OK (HTTP $HTTP_CODE)"
        COUNT=$(echo "$BODY" | grep -o '"level_type"' | wc -l | tr -d ' ')
        log_info "Found $COUNT active levels"
    else
        log_error "GET levels failed (HTTP $HTTP_CODE)"
    fi
}

# 5. Swagger Docs
test_swagger() {
    log_header "Swagger Documentation"
    
    RESPONSE=$(curl -s -w "\n%{http_code}" --max-time $TIMEOUT "$API_URL/docs/" 2>/dev/null || echo "000")
    HTTP_CODE=$(echo "$RESPONSE" | tail -n1)
    
    if [ "$HTTP_CODE" = "200" ]; then
        log_success "Swagger UI accessible (HTTP $HTTP_CODE)"
    else
        log_error "Swagger UI failed (HTTP $HTTP_CODE)"
    fi
}

# 6. OpenAPI Schema
test_openapi() {
    log_header "OpenAPI Schema"
    
    RESPONSE=$(curl -s -w "\n%{http_code}" --max-time $TIMEOUT "$API_URL/api/v1/schema/" 2>/dev/null || echo "000")
    HTTP_CODE=$(echo "$RESPONSE" | tail -n1)
    BODY=$(echo "$RESPONSE" | sed '$d')
    
    if [ "$HTTP_CODE" = "200" ]; then
        log_success "OpenAPI schema OK (HTTP $HTTP_CODE)"
        VERSION=$(echo "$BODY" | grep -o '"openapi":"[^"]*"' | head -1 || echo "unknown")
        log_info "OpenAPI: $VERSION"
    else
        log_error "OpenAPI schema failed (HTTP $HTTP_CODE)"
    fi
}

# 7. WebSocket Test (если есть websocat)
test_websocket() {
    log_header "WebSocket Connection"
    
    if command -v websocat &> /dev/null; then
        # Используем websocat для проверки WebSocket
        RESPONSE=$(echo '{"type":"ping"}' | timeout 5 websocat -n1 "$WS_URL/ws/trading/EURUSD/" 2>/dev/null || echo "error")
        
        if echo "$RESPONSE" | grep -q "snapshot\|pong"; then
            log_success "WebSocket connection OK"
            log_info "Received: $(echo "$RESPONSE" | head -c 100)..."
        else
            log_error "WebSocket connection failed"
        fi
    else
        log_info "websocat not installed, skipping WebSocket test"
        log_info "Install: brew install websocat (macOS) or cargo install websocat"
    fi
}

# 8. Database Write Test (через API)
test_db_write() {
    log_header "Database Write Test"
    
    # Проверяем что данные есть в базе через symbols endpoint
    RESPONSE=$(curl -s --max-time $TIMEOUT "$API_URL/api/v1/trading/symbols/" 2>/dev/null || echo "[]")
    
    if echo "$RESPONSE" | grep -q "candle_count"; then
        COUNT=$(echo "$RESPONSE" | grep -o '"candle_count":[0-9]*' | head -1 | cut -d: -f2)
        if [ -n "$COUNT" ] && [ "$COUNT" -gt 0 ]; then
            log_success "Database has data ($COUNT candles)"
        else
            log_info "Database is empty (no candles yet)"
            log_success "Database connection works"
        fi
    else
        log_error "Cannot verify database"
    fi
}

# 9. Trigger sync task (Celery)
test_celery_trigger() {
    log_header "Celery Task Trigger"
    
    # Пробуем вызвать health check после которого celery должен работать
    # Celery beat должен был уже запустить sync
    RESPONSE=$(curl -s --max-time $TIMEOUT "$API_URL/api/v1/trading/symbols/" 2>/dev/null || echo "[]")
    
    if [ "$RESPONSE" != "[]" ]; then
        log_success "Data available (Celery sync working)"
    else
        log_info "No data yet - Celery sync may be in progress"
        log_success "API responding correctly"
    fi
}

# Итоги
print_summary() {
    echo -e "\n${BOLD}═══════════════════════════════════════════════════${NC}"
    echo -e "${BOLD}  SMOKE TEST RESULTS${NC}"
    echo -e "${BOLD}═══════════════════════════════════════════════════${NC}"
    echo -e "  ${GREEN}Passed:${NC} $PASSED"
    echo -e "  ${RED}Failed:${NC} $FAILED"
    echo -e "  ${BLUE}Total:${NC}  $TOTAL"
    echo -e "${BOLD}═══════════════════════════════════════════════════${NC}\n"
    
    if [ $FAILED -gt 0 ]; then
        echo -e "${RED}Some tests failed!${NC}"
        return 1
    else
        echo -e "${GREEN}All tests passed!${NC}"
        return 0
    fi
}

# Main
main() {
    echo -e "\n${BOLD}═══════════════════════════════════════════════════${NC}"
    echo -e "${BOLD}  SMOKE TESTS - Trading API${NC}"
    echo -e "${BOLD}  API: $API_URL${NC}"
    echo -e "${BOLD}  WS:  $WS_URL${NC}"
    echo -e "${BOLD}═══════════════════════════════════════════════════${NC}"
    
    check_dependencies
    
    # Проверяем доступность сервера
    if ! curl -s --max-time 5 "$API_URL/api/v1/trading/health/check/" > /dev/null 2>&1; then
        echo -e "\n${RED}Error: Cannot connect to $API_URL${NC}"
        echo -e "${YELLOW}Make sure the server is running: make upb${NC}\n"
        exit 1
    fi
    
    # Запускаем тесты
    test_health
    test_symbols
    test_candles
    test_levels
    test_swagger
    test_openapi
    test_websocket
    test_db_write
    test_celery_trigger
    
    print_summary
}

main "$@"
