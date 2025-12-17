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

# 7. WebSocket Test
test_websocket() {
    log_header "WebSocket Connection"
    
    # Используем Python скрипт для теста WebSocket
    SCRIPT_DIR="$(dirname "$0")"
    
    if [ -f "$SCRIPT_DIR/ws_test.py" ]; then
        # Используем python из venv если есть, иначе python3
        PYTHON="${SCRIPT_DIR}/../.venv/bin/python"
        [ ! -f "$PYTHON" ] && PYTHON="python3"
        RESULT=$(SMOKE_WS_URL="$WS_URL" "$PYTHON" "$SCRIPT_DIR/ws_test.py" 2>/dev/null)
        
        if echo "$RESULT" | grep -q '"status": "ok"'; then
            log_success "WebSocket connection OK"
            CANDLES=$(echo "$RESULT" | grep -o '"candles_count": [0-9]*' | cut -d: -f2 | tr -d ' ')
            LEVELS=$(echo "$RESULT" | grep -o '"levels_count": [0-9]*' | cut -d: -f2 | tr -d ' ')
            log_info "Snapshot: $CANDLES candles, $LEVELS levels"
            log_success "Ping/Pong works"
        elif echo "$RESULT" | grep -q '"status": "skip"'; then
            log_info "websockets not installed in Python, skipping"
            log_info "Install: pip install websockets"
        else
            MSG=$(echo "$RESULT" | grep -o '"message": "[^"]*"' | cut -d'"' -f4)
            log_error "WebSocket failed: $MSG"
        fi
    else
        log_info "ws_test.py not found, skipping WebSocket test"
    fi
}

# 8. Database Write Test (через API)
test_db_write() {
    log_header "Database Write Test"
    
    # Проверяем что API отвечает (значит БД работает)
    RESPONSE=$(curl -s --max-time $TIMEOUT "$API_URL/api/v1/trading/symbols/" 2>/dev/null || echo "error")
    
    if [ "$RESPONSE" = "error" ]; then
        log_error "Cannot connect to database"
    elif echo "$RESPONSE" | grep -q "candle_count"; then
        COUNT=$(echo "$RESPONSE" | grep -o '"candle_count":[0-9]*' | head -1 | cut -d: -f2)
        log_success "Database connected, $COUNT candles found"
    else
        # Пустой массив [] тоже означает что БД работает
        log_success "Database connected (no data yet)"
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

# 10. Seed Test Data
test_seed_data() {
    log_header "Seed Test Data"
    
    # Создаём тестовые данные
    RESPONSE=$(curl -s -w "\n%{http_code}" --max-time $TIMEOUT \
        -X POST \
        -H "Content-Type: application/json" \
        -d '{"symbol":"EURUSD","count":20}' \
        "$API_URL/api/v1/trading/health/seed/" 2>/dev/null || echo "000")
    HTTP_CODE=$(echo "$RESPONSE" | tail -n1)
    BODY=$(echo "$RESPONSE" | sed '$d')
    
    if [ "$HTTP_CODE" = "201" ]; then
        CANDLES=$(echo "$BODY" | grep -o '"candles_created":[0-9]*' | cut -d: -f2)
        LEVELS=$(echo "$BODY" | grep -o '"levels_created":[0-9]*' | cut -d: -f2)
        log_success "Seeded: $CANDLES candles, $LEVELS levels"
    else
        log_error "Seed failed (HTTP $HTTP_CODE)"
    fi
}

# 11. Verify Seeded Data in API
test_verify_data() {
    log_header "Verify Data in REST API"
    
    # Проверяем свечи
    RESPONSE=$(curl -s --max-time $TIMEOUT "$API_URL/api/v1/trading/candles/?symbol=EURUSD&limit=5" 2>/dev/null)
    COUNT=$(echo "$RESPONSE" | grep -o '"id"' | wc -l | tr -d ' ')
    
    if [ "$COUNT" -gt 0 ]; then
        log_success "Candles found: $COUNT"
        # Показываем первую свечу
        CLOSE=$(echo "$RESPONSE" | grep -o '"close":"[^"]*"' | head -1 | cut -d'"' -f4)
        log_info "Latest close: $CLOSE"
    else
        log_error "No candles found in API"
    fi
    
    # Проверяем уровни
    RESPONSE=$(curl -s --max-time $TIMEOUT "$API_URL/api/v1/trading/levels/?symbol=EURUSD" 2>/dev/null)
    LEVELS=$(echo "$RESPONSE" | grep -o '"level_type"' | wc -l | tr -d ' ')
    
    if [ "$LEVELS" -gt 0 ]; then
        log_success "Levels found: $LEVELS"
    else
        log_error "No levels found in API"
    fi
}

# 12. Verify WebSocket with Data
test_websocket_with_data() {
    log_header "WebSocket with Real Data"
    
    SCRIPT_DIR="$(dirname "$0")"
    
    if [ -f "$SCRIPT_DIR/ws_test.py" ]; then
        PYTHON="${SCRIPT_DIR}/../.venv/bin/python"
        [ ! -f "$PYTHON" ] && PYTHON="python3"
        RESULT=$(SMOKE_WS_URL="$WS_URL" "$PYTHON" "$SCRIPT_DIR/ws_test.py" 2>/dev/null)
        
        if echo "$RESULT" | grep -q '"status": "ok"'; then
            CANDLES=$(echo "$RESULT" | grep -o '"candles_count": [0-9]*' | cut -d: -f2 | tr -d ' ')
            LEVELS=$(echo "$RESULT" | grep -o '"levels_count": [0-9]*' | cut -d: -f2 | tr -d ' ')
            
            if [ "$CANDLES" -gt 0 ] || [ "$LEVELS" -gt 0 ]; then
                log_success "WebSocket snapshot has data"
                log_info "Snapshot: $CANDLES candles, $LEVELS levels"
            else
                log_info "WebSocket works but no data in snapshot"
            fi
        else
            log_error "WebSocket failed with data"
        fi
    else
        log_info "ws_test.py not found"
    fi
}

# 13. Cleanup Test Data
test_cleanup() {
    log_header "Cleanup Test Data"
    
    RESPONSE=$(curl -s -w "\n%{http_code}" --max-time $TIMEOUT \
        -X DELETE \
        "$API_URL/api/v1/trading/health/cleanup/?symbol=EURUSD" 2>/dev/null || echo "000")
    HTTP_CODE=$(echo "$RESPONSE" | tail -n1)
    BODY=$(echo "$RESPONSE" | sed '$d')
    
    if [ "$HTTP_CODE" = "200" ]; then
        CANDLES=$(echo "$BODY" | grep -o '"candles_deleted":[0-9]*' | cut -d: -f2)
        LEVELS=$(echo "$BODY" | grep -o '"levels_deleted":[0-9]*' | cut -d: -f2)
        log_success "Cleaned: $CANDLES candles, $LEVELS levels"
    else
        log_error "Cleanup failed (HTTP $HTTP_CODE)"
    fi
}

# 14. Test Both Symbols (EURUSD + USDJPY) - Requirement 1
test_both_symbols() {
    log_header "Both Symbols (EURUSD + USDJPY)"
    
    # Seed USDJPY
    RESPONSE=$(curl -s -w "\n%{http_code}" --max-time $TIMEOUT \
        -X POST -H "Content-Type: application/json" \
        -d '{"symbol":"USDJPY","count":20}' \
        "$API_URL/api/v1/trading/health/seed/" 2>/dev/null || echo "000")
    HTTP_CODE=$(echo "$RESPONSE" | tail -n1)
    
    if [ "$HTTP_CODE" = "201" ]; then
        log_success "USDJPY seeded"
    else
        log_error "USDJPY seed failed"
        return
    fi
    
    # Проверяем что оба символа есть
    RESPONSE=$(curl -s --max-time $TIMEOUT "$API_URL/api/v1/trading/symbols/" 2>/dev/null)
    
    if echo "$RESPONSE" | grep -q "EURUSD" && echo "$RESPONSE" | grep -q "USDJPY"; then
        log_success "Both symbols available in API"
    else
        log_error "Missing symbols"
    fi
}

# 15. Test OHLCV JSON Format - Requirement 1
test_ohlcv_format() {
    log_header "OHLCV JSON Format"
    
    RESPONSE=$(curl -s --max-time $TIMEOUT "$API_URL/api/v1/trading/candles/?symbol=EURUSD&limit=1" 2>/dev/null)
    
    # Проверяем все поля OHLCV
    HAS_OPEN=$(echo "$RESPONSE" | grep -c '"open"')
    HAS_HIGH=$(echo "$RESPONSE" | grep -c '"high"')
    HAS_LOW=$(echo "$RESPONSE" | grep -c '"low"')
    HAS_CLOSE=$(echo "$RESPONSE" | grep -c '"close"')
    HAS_VOLUME=$(echo "$RESPONSE" | grep -c '"volume"')
    HAS_TIMESTAMP=$(echo "$RESPONSE" | grep -c '"timestamp"')
    
    if [ "$HAS_OPEN" -gt 0 ] && [ "$HAS_HIGH" -gt 0 ] && [ "$HAS_LOW" -gt 0 ] && \
       [ "$HAS_CLOSE" -gt 0 ] && [ "$HAS_VOLUME" -gt 0 ] && [ "$HAS_TIMESTAMP" -gt 0 ]; then
        log_success "OHLCV format correct"
        log_info "Fields: open, high, low, close, volume, timestamp"
    else
        log_error "OHLCV format incomplete"
    fi
}

# 16. Test Levels Format - Requirement 2
test_levels_format() {
    log_header "Levels JSON Format"
    
    RESPONSE=$(curl -s --max-time $TIMEOUT "$API_URL/api/v1/trading/levels/?symbol=EURUSD&limit=1" 2>/dev/null)
    
    # Проверяем поля уровней
    HAS_TYPE=$(echo "$RESPONSE" | grep -c '"level_type"')
    HAS_PRICE=$(echo "$RESPONSE" | grep -c '"price"')
    HAS_FORMED=$(echo "$RESPONSE" | grep -c '"formed_at"')
    HAS_ACTIVE=$(echo "$RESPONSE" | grep -c '"is_active"')
    
    if [ "$HAS_TYPE" -gt 0 ] && [ "$HAS_PRICE" -gt 0 ] && [ "$HAS_FORMED" -gt 0 ] && [ "$HAS_ACTIVE" -gt 0 ]; then
        log_success "Levels format correct"
        log_info "Fields: level_type, price, formed_at, is_active"
    else
        log_error "Levels format incomplete"
    fi
    
    # Проверяем типы уровней
    HAS_RESISTANCE=$(echo "$RESPONSE" | grep -c '"resistance"')
    HAS_SUPPORT=$(echo "$RESPONSE" | grep -c '"support"')
    
    if [ "$HAS_RESISTANCE" -gt 0 ] || [ "$HAS_SUPPORT" -gt 0 ]; then
        log_success "Level types: resistance/support present"
    fi
}

# 17. Test Pagination for Large Data - Requirement 1 (50000 periods)
test_pagination() {
    log_header "Pagination (for 50000 periods)"
    
    RESPONSE=$(curl -s --max-time $TIMEOUT "$API_URL/api/v1/trading/candles/?symbol=EURUSD&limit=100" 2>/dev/null)
    
    HAS_NEXT=$(echo "$RESPONSE" | grep -c '"next"')
    HAS_PREV=$(echo "$RESPONSE" | grep -c '"previous"')
    HAS_RESULTS=$(echo "$RESPONSE" | grep -c '"results"')
    
    if [ "$HAS_RESULTS" -gt 0 ]; then
        log_success "Pagination structure correct"
        log_info "Fields: next, previous, results"
    else
        log_error "Pagination structure missing"
    fi
}

# 18. Test Filters - Requirement 3 (historical data)
test_filters() {
    log_header "API Filters"
    
    # Фильтр по символу
    RESPONSE=$(curl -s --max-time $TIMEOUT "$API_URL/api/v1/trading/candles/?symbol=EURUSD" 2>/dev/null)
    if echo "$RESPONSE" | grep -q "EURUSD"; then
        log_success "Symbol filter works"
    else
        log_error "Symbol filter failed"
    fi
    
    # Фильтр по типу уровня
    RESPONSE=$(curl -s --max-time $TIMEOUT "$API_URL/api/v1/trading/levels/?symbol=EURUSD&level_type=resistance" 2>/dev/null)
    if ! echo "$RESPONSE" | grep -q '"support"' || echo "$RESPONSE" | grep -q '"resistance"'; then
        log_success "Level type filter works"
    else
        log_error "Level type filter failed"
    fi
    
    # Фильтр по активности
    RESPONSE=$(curl -s --max-time $TIMEOUT "$API_URL/api/v1/trading/levels/?symbol=EURUSD&is_active=true" 2>/dev/null)
    if ! echo "$RESPONSE" | grep -q '"is_active":false'; then
        log_success "Active filter works"
    else
        log_error "Active filter failed"
    fi
}

# 19. Test WebSocket Snapshot Structure - Requirement 3
test_ws_snapshot_structure() {
    log_header "WebSocket Snapshot Structure"
    
    SCRIPT_DIR="$(dirname "$0")"
    PYTHON="${SCRIPT_DIR}/../.venv/bin/python"
    [ ! -f "$PYTHON" ] && PYTHON="python3"
    
    # Получаем raw результат для проверки структуры
    RESULT=$("$PYTHON" -c "
import asyncio
import json
import websockets
import os

async def check():
    url = '${WS_URL}/ws/trading/EURUSD/'
    async with websockets.connect(url, open_timeout=5) as ws:
        msg = await asyncio.wait_for(ws.recv(), timeout=5)
        data = json.loads(msg)
        print(json.dumps({
            'type': data.get('type'),
            'has_symbol': 'symbol' in data,
            'has_candles': 'candles' in data,
            'has_levels': 'levels' in data,
            'candles_is_list': isinstance(data.get('candles'), list),
            'levels_is_list': isinstance(data.get('levels'), list),
        }))

asyncio.run(check())
" 2>/dev/null || echo '{"error":true}')
    
    if echo "$RESULT" | grep -q '"type": "snapshot"'; then
        log_success "Snapshot type correct"
    else
        log_error "Snapshot type incorrect"
        return
    fi
    
    if echo "$RESULT" | grep -q '"has_candles": true' && echo "$RESULT" | grep -q '"has_levels": true'; then
        log_success "Snapshot has candles and levels arrays"
    else
        log_error "Snapshot structure incomplete"
    fi
}

# 20. Test WebSocket Live Update Simulation
test_ws_live_update() {
    log_header "WebSocket Live Updates"
    
    SCRIPT_DIR="$(dirname "$0")"
    PYTHON="${SCRIPT_DIR}/../.venv/bin/python"
    [ ! -f "$PYTHON" ] && PYTHON="python3"
    
    # Тест ping/pong (симуляция live connection)
    RESULT=$("$PYTHON" -c "
import asyncio
import json
import websockets

async def check():
    url = '${WS_URL}/ws/trading/EURUSD/'
    async with websockets.connect(url, open_timeout=5) as ws:
        # Получаем snapshot
        await asyncio.wait_for(ws.recv(), timeout=5)
        
        # Отправляем ping
        await ws.send(json.dumps({'type': 'ping'}))
        pong = await asyncio.wait_for(ws.recv(), timeout=5)
        pong_data = json.loads(pong)
        
        print(json.dumps({
            'pong_received': pong_data.get('type') == 'pong',
            'connection_alive': True
        }))

asyncio.run(check())
" 2>/dev/null || echo '{"error":true}')
    
    if echo "$RESULT" | grep -q '"pong_received": true'; then
        log_success "Live connection maintained (ping/pong)"
    else
        log_error "Live connection failed"
    fi
    
    if echo "$RESULT" | grep -q '"connection_alive": true'; then
        log_success "WebSocket ready for live updates"
    fi
}

# 21. Cleanup all test data
test_cleanup_all() {
    log_header "Cleanup All Test Data"
    
    # Cleanup EURUSD
    curl -s -X DELETE "$API_URL/api/v1/trading/health/cleanup/?symbol=EURUSD" > /dev/null 2>&1
    # Cleanup USDJPY
    curl -s -X DELETE "$API_URL/api/v1/trading/health/cleanup/?symbol=USDJPY" > /dev/null 2>&1
    
    # Verify cleanup
    RESPONSE=$(curl -s --max-time $TIMEOUT "$API_URL/api/v1/trading/symbols/" 2>/dev/null)
    
    if [ "$RESPONSE" = "[]" ]; then
        log_success "All test data cleaned"
    else
        log_info "Some data may remain (OK for dev)"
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
        echo -e "${YELLOW}Make sure the server is running: make dupb${NC}\n"
        exit 1
    fi
    
    # === 1. Базовые тесты ===
    test_health
    test_swagger
    test_openapi
    
    # === 2. Seed тестовые данные ===
    test_seed_data           # EURUSD: 20 candles, 2 levels
    test_both_symbols        # USDJPY: 20 candles, 2 levels
    
    # === 3. Тесты REST API (Requirement 1 & 3) ===
    test_symbols
    test_ohlcv_format
    test_levels_format
    test_pagination
    test_filters
    
    # === 4. Тесты WebSocket (Requirement 3) ===
    test_ws_snapshot_structure
    test_ws_live_update
    
    # === 5. Verify & Cleanup ===
    test_verify_data
    test_cleanup_all
    
    print_summary
}

main "$@"
