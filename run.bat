@echo off
chcp 65001 >nul

echo ========================================
echo  DICloak HTTP API 接口测试
echo ========================================

REM 安装依赖（首次运行）
REM pip install -r requirements.txt

REM 运行所有测试
echo.
echo [运行全部测试]
python -m pytest -v --alluredir=reports/allure-results --clean-alluredir

REM 如需只运行某个模块：
REM python -m pytest tests/test_proxy -v --alluredir=reports/allure-results
REM python -m pytest tests/test_env_group -v --alluredir=reports/allure-results
REM python -m pytest tests/test_env -v --alluredir=reports/allure-results
REM python -m pytest tests/test_member -v --alluredir=reports/allure-results

REM 生成 Allure 报告（需安装 allure 命令行）
REM allure serve reports/allure-results

echo.
echo 测试完成！
pause
