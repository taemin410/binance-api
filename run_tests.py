#!/usr/bin/env python3
"""
Simple test runner for the Binance WebSocket project
"""

import subprocess
import sys
import os

def run_tests():
    """Run the test suite"""
    print("🧪 Running Binance WebSocket Tests...")
    print("=" * 50)
    
    # Check if we're in the right directory
    if not os.path.exists('tests/'):
        print("❌ Error: tests/ directory not found!")
        print("   Make sure you're in the project root directory.")
        return False
    
    # Check if pytest is available
    try:
        import pytest
    except ImportError:
        print("❌ Error: pytest not found!")
        print("   Install dev dependencies with: uv sync --extra dev")
        return False
    
    # Run tests with pytest
    try:
        result = subprocess.run([
            sys.executable, '-m', 'pytest',
            'tests/',
            '-v',
            '--tb=short',
            '--color=yes'
        ], capture_output=False)
        
        if result.returncode == 0:
            print("\n✅ All tests passed!")
            return True
        else:
            print(f"\n❌ Some tests failed (exit code: {result.returncode})")
            return False
            
    except Exception as e:
        print(f"❌ Error running tests: {e}")
        return False

def run_specific_test(test_file):
    """Run a specific test file"""
    print(f"🧪 Running specific test: {test_file}")
    print("=" * 50)
    
    try:
        result = subprocess.run([
            sys.executable, '-m', 'pytest',
            test_file,
            '-v',
            '--tb=short',
            '--color=yes'
        ], capture_output=False)
        
        if result.returncode == 0:
            print("\n✅ Test passed!")
            return True
        else:
            print(f"\n❌ Test failed (exit code: {result.returncode})")
            return False
            
    except Exception as e:
        print(f"❌ Error running test: {e}")
        return False

def show_test_coverage():
    """Show test coverage report"""
    print("📊 Running tests with coverage...")
    print("=" * 50)
    
    try:
        result = subprocess.run([
            sys.executable, '-m', 'pytest',
            'tests/',
            '--cov=binance_websocket',
            '--cov-report=term-missing',
            '--cov-report=html',
            '-v'
        ], capture_output=False)
        
        if result.returncode == 0:
            print("\n✅ Coverage report generated!")
            print("   HTML report available in: htmlcov/index.html")
            return True
        else:
            print(f"\n❌ Coverage report failed (exit code: {result.returncode})")
            return False
            
    except Exception as e:
        print(f"❌ Error generating coverage: {e}")
        return False

def main():
    """Main function"""
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        
        if command == 'coverage':
            show_test_coverage()
        elif command == 'specific':
            if len(sys.argv) > 2:
                test_file = sys.argv[2]
                run_specific_test(test_file)
            else:
                print("❌ Please specify a test file: python run_tests.py specific tests/test_file.py")
        else:
            print(f"❌ Unknown command: {command}")
            print("   Available commands: coverage, specific")
    else:
        # Default: run all tests
        run_tests()

if __name__ == "__main__":
    main() 