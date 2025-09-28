#!/usr/bin/env python3
"""
Test runner for Financial Document Analyzer edge case tests
"""

import os
import sys
import subprocess
import argparse
from pathlib import Path

def run_command(command, description):
    """Run a command and handle errors"""
    print(f"\n{'='*60}")
    print(f"Running: {description}")
    print(f"Command: {command}")
    print(f"{'='*60}")
    
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        print("✅ SUCCESS")
        if result.stdout:
            print("STDOUT:")
            print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print("❌ FAILED")
        print(f"Return code: {e.returncode}")
        if e.stdout:
            print("STDOUT:")
            print(e.stdout)
        if e.stderr:
            print("STDERR:")
            print(e.stderr)
        return False

def check_system_requirements():
    """Check if system requirements are met"""
    print("🔍 Checking system requirements...")
    
    # Check if backend is running
    try:
        import requests
        response = requests.get("http://localhost:8000/api/v1/health", timeout=5)
        if response.status_code == 200:
            print("✅ Backend is running")
        else:
            print("❌ Backend is not responding correctly")
            return False
    except Exception as e:
        print(f"❌ Backend is not running: {e}")
        return False
    
    # Check if Redis is running
    try:
        import redis
        r = redis.Redis(host='localhost', port=6379, db=0)
        r.ping()
        print("✅ Redis is running")
    except Exception as e:
        print(f"❌ Redis is not running: {e}")
        return False
    
    # Check if Celery is running
    try:
        result = subprocess.run("ps aux | grep celery | grep -v grep", shell=True, capture_output=True, text=True)
        if result.returncode == 0 and result.stdout.strip():
            print("✅ Celery workers are running")
        else:
            print("❌ Celery workers are not running")
            return False
    except Exception as e:
        print(f"❌ Could not check Celery: {e}")
        return False
    
    return True

def run_unit_tests():
    """Run unit tests"""
    return run_command(
        "python -m pytest tests/unit/ -v --tb=short --html=reports/unit_tests.html --self-contained-html",
        "Unit Tests"
    )

def run_integration_tests():
    """Run integration tests"""
    return run_command(
        "python -m pytest tests/integration/ -v --tb=short --html=reports/integration_tests.html --self-contained-html",
        "Integration Tests"
    )

def run_performance_tests():
    """Run performance tests"""
    return run_command(
        "python -m pytest tests/performance/ -v --tb=short --html=reports/performance_tests.html --self-contained-html",
        "Performance Tests"
    )

def run_edge_case_tests():
    """Run all edge case tests"""
    return run_command(
        "python -m pytest tests/ -k 'edge_case' -v --tb=short --html=reports/edge_case_tests.html --self-contained-html",
        "Edge Case Tests"
    )

def run_all_tests():
    """Run all tests"""
    return run_command(
        "python -m pytest tests/ -v --tb=short --html=reports/all_tests.html --self-contained-html",
        "All Tests"
    )

def generate_test_report():
    """Generate comprehensive test report"""
    print("\n📊 Generating test report...")
    
    # Create reports directory
    os.makedirs("reports", exist_ok=True)
    
    # Generate coverage report
    run_command(
        "python -m pytest tests/ --cov=. --cov-report=html:reports/coverage --cov-report=term",
        "Coverage Report"
    )
    
    # Generate test summary
    try:
        with open("reports/test_summary.md", "w") as f:
            f.write("# Financial Document Analyzer - Test Summary\n\n")
            f.write("## Edge Case Testing Results\n\n")
            f.write("This report summarizes the comprehensive edge case testing performed on the Financial Document Analyzer.\n\n")
            f.write("### Test Categories\n\n")
            f.write("1. **Unit Tests** - Individual component testing\n")
            f.write("2. **Integration Tests** - API endpoint testing\n")
            f.write("3. **Performance Tests** - Concurrent user testing\n")
            f.write("4. **Edge Case Tests** - Specific edge case scenarios\n\n")
            f.write("### Edge Cases Tested\n\n")
            f.write("- Corrupted PDF handling\n")
            f.write("- Password-protected PDF rejection\n")
            f.write("- Large file size validation\n")
            f.write("- Malicious file detection\n")
            f.write("- Query validation and sanitization\n")
            f.write("- System resource monitoring\n")
            f.write("- Concurrent user handling\n")
            f.write("- Memory management\n")
            f.write("- Error handling and recovery\n\n")
            f.write("### Test Reports\n\n")
            f.write("- Unit Tests: `reports/unit_tests.html`\n")
            f.write("- Integration Tests: `reports/integration_tests.html`\n")
            f.write("- Performance Tests: `reports/performance_tests.html`\n")
            f.write("- Edge Case Tests: `reports/edge_case_tests.html`\n")
            f.write("- Coverage Report: `reports/coverage/index.html`\n")
        
        print("✅ Test summary generated: reports/test_summary.md")
    except Exception as e:
        print(f"❌ Failed to generate test summary: {e}")

def main():
    """Main test runner"""
    parser = argparse.ArgumentParser(description="Run Financial Document Analyzer tests")
    parser.add_argument("--type", choices=["unit", "integration", "performance", "edge-case", "all"], 
                       default="all", help="Type of tests to run")
    parser.add_argument("--skip-requirements", action="store_true", 
                       help="Skip system requirements check")
    parser.add_argument("--report", action="store_true", 
                       help="Generate test report")
    
    args = parser.parse_args()
    
    print("🧪 Financial Document Analyzer - Test Runner")
    print("=" * 60)
    
    # Check system requirements
    if not args.skip_requirements:
        if not check_system_requirements():
            print("\n❌ System requirements not met. Please ensure:")
            print("   - Backend is running on port 8000")
            print("   - Redis is running on port 6379")
            print("   - Celery workers are running")
            print("\nUse --skip-requirements to skip this check.")
            sys.exit(1)
    
    # Create reports directory
    os.makedirs("reports", exist_ok=True)
    
    # Run tests based on type
    success = True
    
    if args.type == "unit":
        success = run_unit_tests()
    elif args.type == "integration":
        success = run_integration_tests()
    elif args.type == "performance":
        success = run_performance_tests()
    elif args.type == "edge-case":
        success = run_edge_case_tests()
    elif args.type == "all":
        success = (
            run_unit_tests() and
            run_integration_tests() and
            run_performance_tests() and
            run_edge_case_tests()
        )
    
    # Generate report if requested
    if args.report:
        generate_test_report()
    
    # Final summary
    print(f"\n{'='*60}")
    if success:
        print("🎉 ALL TESTS PASSED!")
        print("✅ Edge case handling is working correctly")
        print("✅ System is ready for production")
    else:
        print("❌ SOME TESTS FAILED!")
        print("🔧 Please review the test output and fix issues")
    print(f"{'='*60}")
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
