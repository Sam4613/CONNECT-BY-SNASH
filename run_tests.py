#!/usr/bin/env python3
"""Test runner script for Connect by Snash framework.

This script provides a comprehensive test execution interface with:
- Multiple test suite execution (unit, integration, performance, security)
- Detailed reporting and metrics
- Coverage analysis
- Performance benchmarking
- Security vulnerability scanning
- CI/CD integration support
"""

import os
import sys
import argparse
import subprocess
import json
import time
from datetime import datetime
from pathlib import Path
import xml.etree.ElementTree as ET

# Add project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))


class TestRunner:
    """Comprehensive test runner for Connect by Snash framework."""
    
    def __init__(self):
        self.project_root = Path(__file__).parent
        self.test_results = {}
        self.start_time = None
        self.end_time = None
        
    def setup_environment(self):
        """Setup test environment and dependencies."""
        print("🔧 Setting up test environment...")
        
        # Set environment variables for testing
        os.environ['TESTING'] = 'true'
        os.environ['PYTHONPATH'] = str(self.project_root)
        
        # Create necessary directories
        test_dirs = [
            'test_reports',
            'test_reports/coverage',
            'test_reports/performance',
            'test_reports/security',
            'logs/test_logs'
        ]
        
        for test_dir in test_dirs:
            (self.project_root / test_dir).mkdir(parents=True, exist_ok=True)
        
        print("✅ Test environment setup complete")
    
    def run_unit_tests(self, verbose=False):
        """Run unit tests with coverage."""
        print("\n🧪 Running unit tests...")
        
        cmd = [
            'python', '-m', 'pytest',
            'tests/unit/',
            '-v' if verbose else '-q',
            '--tb=short',
            '--cov=backend',
            '--cov-report=html:test_reports/coverage/unit',
            '--cov-report=xml:test_reports/coverage/unit_coverage.xml',
            '--cov-report=term-missing',
            '--junit-xml=test_reports/unit_results.xml',
            '--cov-fail-under=85',
            '-m', 'unit'
        ]
        
        start_time = time.time()
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=self.project_root)
        end_time = time.time()
        
        self.test_results['unit'] = {
            'exit_code': result.returncode,
            'duration': end_time - start_time,
            'stdout': result.stdout,
            'stderr': result.stderr,
            'timestamp': datetime.now().isoformat()
        }
        
        if result.returncode == 0:
            print("✅ Unit tests passed")
        else:
            print("❌ Unit tests failed")
            if verbose:
                print(f"STDOUT: {result.stdout}")
                print(f"STDERR: {result.stderr}")
        
        return result.returncode == 0
    
    def run_integration_tests(self, verbose=False):
        """Run integration tests."""
        print("\n🔗 Running integration tests...")
        
        cmd = [
            'python', '-m', 'pytest',
            'tests/integration/',
            '-v' if verbose else '-q',
            '--tb=short',
            '--junit-xml=test_reports/integration_results.xml',
            '-m', 'integration',
            '--timeout=300'  # 5 minute timeout for integration tests
        ]
        
        start_time = time.time()
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=self.project_root)
        end_time = time.time()
        
        self.test_results['integration'] = {
            'exit_code': result.returncode,
            'duration': end_time - start_time,
            'stdout': result.stdout,
            'stderr': result.stderr,
            'timestamp': datetime.now().isoformat()
        }
        
        if result.returncode == 0:
            print("✅ Integration tests passed")
        else:
            print("❌ Integration tests failed")
            if verbose:
                print(f"STDOUT: {result.stdout}")
                print(f"STDERR: {result.stderr}")
        
        return result.returncode == 0
    
    def run_performance_tests(self, verbose=False):
        """Run performance tests and benchmarks."""
        print("\n⚡ Running performance tests...")
        
        cmd = [
            'python', '-m', 'pytest',
            'tests/performance/',
            '-v' if verbose else '-q',
            '--tb=short',
            '--junit-xml=test_reports/performance_results.xml',
            '-m', 'performance',
            '--timeout=600',  # 10 minute timeout for performance tests
            '--benchmark-json=test_reports/performance/benchmark_results.json'
        ]
        
        start_time = time.time()
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=self.project_root)
        end_time = time.time()
        
        self.test_results['performance'] = {
            'exit_code': result.returncode,
            'duration': end_time - start_time,
            'stdout': result.stdout,
            'stderr': result.stderr,
            'timestamp': datetime.now().isoformat()
        }
        
        if result.returncode == 0:
            print("✅ Performance tests passed")
        else:
            print("❌ Performance tests failed")
            if verbose:
                print(f"STDOUT: {result.stdout}")
                print(f"STDERR: {result.stderr}")
        
        return result.returncode == 0
    
    def run_security_tests(self, verbose=False):
        """Run security tests and vulnerability scans."""
        print("\n🔒 Running security tests...")
        
        cmd = [
            'python', '-m', 'pytest',
            'tests/security/',
            '-v' if verbose else '-q',
            '--tb=short',
            '--junit-xml=test_reports/security_results.xml',
            '-m', 'security',
            '--timeout=300'  # 5 minute timeout for security tests
        ]
        
        start_time = time.time()
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=self.project_root)
        end_time = time.time()
        
        self.test_results['security'] = {
            'exit_code': result.returncode,
            'duration': end_time - start_time,
            'stdout': result.stdout,
            'stderr': result.stderr,
            'timestamp': datetime.now().isoformat()
        }
        
        if result.returncode == 0:
            print("✅ Security tests passed")
        else:
            print("❌ Security tests failed")
            if verbose:
                print(f"STDOUT: {result.stdout}")
                print(f"STDERR: {result.stderr}")
        
        return result.returncode == 0
    
    def run_linting_and_formatting(self):
        """Run code linting and formatting checks."""
        print("\n📝 Running code quality checks...")
        
        # Run flake8 for linting
        flake8_cmd = ['python', '-m', 'flake8', 'backend/', 'tests/', '--max-line-length=120']
        flake8_result = subprocess.run(flake8_cmd, capture_output=True, text=True, cwd=self.project_root)
        
        # Run black for formatting check
        black_cmd = ['python', '-m', 'black', '--check', '--diff', 'backend/', 'tests/']
        black_result = subprocess.run(black_cmd, capture_output=True, text=True, cwd=self.project_root)
        
        # Run isort for import sorting check
        isort_cmd = ['python', '-m', 'isort', '--check-only', '--diff', 'backend/', 'tests/']
        isort_result = subprocess.run(isort_cmd, capture_output=True, text=True, cwd=self.project_root)
        
        self.test_results['code_quality'] = {
            'flake8': {
                'exit_code': flake8_result.returncode,
                'stdout': flake8_result.stdout,
                'stderr': flake8_result.stderr
            },
            'black': {
                'exit_code': black_result.returncode,
                'stdout': black_result.stdout,
                'stderr': black_result.stderr
            },
            'isort': {
                'exit_code': isort_result.returncode,
                'stdout': isort_result.stdout,
                'stderr': isort_result.stderr
            }
        }
        
        all_passed = all([
            flake8_result.returncode == 0,
            black_result.returncode == 0,
            isort_result.returncode == 0
        ])
        
        if all_passed:
            print("✅ Code quality checks passed")
        else:
            print("❌ Code quality checks failed")
            if flake8_result.returncode != 0:
                print(f"Flake8 issues: {flake8_result.stdout}")
            if black_result.returncode != 0:
                print(f"Black formatting issues: {black_result.stdout}")
            if isort_result.returncode != 0:
                print(f"Import sorting issues: {isort_result.stdout}")
        
        return all_passed
    
    def generate_coverage_report(self):
        """Generate comprehensive coverage report."""
        print("\n📊 Generating coverage report...")
        
        # Combine coverage from all test runs
        cmd = [
            'python', '-m', 'coverage', 'combine',
            '--append'
        ]
        subprocess.run(cmd, cwd=self.project_root)
        
        # Generate HTML report
        html_cmd = [
            'python', '-m', 'coverage', 'html',
            '-d', 'test_reports/coverage/combined'
        ]
        subprocess.run(html_cmd, cwd=self.project_root)
        
        # Generate XML report for CI/CD
        xml_cmd = [
            'python', '-m', 'coverage', 'xml',
            '-o', 'test_reports/coverage/combined_coverage.xml'
        ]
        subprocess.run(xml_cmd, cwd=self.project_root)
        
        # Get coverage percentage
        report_cmd = ['python', '-m', 'coverage', 'report', '--format=total']
        result = subprocess.run(report_cmd, capture_output=True, text=True, cwd=self.project_root)
        
        try:
            coverage_percentage = float(result.stdout.strip())
            print(f"📈 Overall test coverage: {coverage_percentage:.1f}%")
            return coverage_percentage
        except (ValueError, AttributeError):
            print("⚠️  Could not determine coverage percentage")
            return 0.0
    
    def parse_test_results(self):
        """Parse test results from XML files."""
        results_summary = {
            'total_tests': 0,
            'passed_tests': 0,
            'failed_tests': 0,
            'skipped_tests': 0,
            'error_tests': 0,
            'test_suites': {}
        }
        
        xml_files = [
            ('unit', 'test_reports/unit_results.xml'),
            ('integration', 'test_reports/integration_results.xml'),
            ('performance', 'test_reports/performance_results.xml'),
            ('security', 'test_reports/security_results.xml')
        ]
        
        for suite_name, xml_file in xml_files:
            xml_path = self.project_root / xml_file
            if xml_path.exists():
                try:
                    tree = ET.parse(xml_path)
                    root = tree.getroot()
                    
                    suite_results = {
                        'tests': int(root.get('tests', 0)),
                        'failures': int(root.get('failures', 0)),
                        'errors': int(root.get('errors', 0)),
                        'skipped': int(root.get('skipped', 0)),
                        'time': float(root.get('time', 0))
                    }
                    
                    suite_results['passed'] = (
                        suite_results['tests'] - 
                        suite_results['failures'] - 
                        suite_results['errors'] - 
                        suite_results['skipped']
                    )
                    
                    results_summary['test_suites'][suite_name] = suite_results
                    results_summary['total_tests'] += suite_results['tests']
                    results_summary['passed_tests'] += suite_results['passed']
                    results_summary['failed_tests'] += suite_results['failures']
                    results_summary['error_tests'] += suite_results['errors']
                    results_summary['skipped_tests'] += suite_results['skipped']
                    
                except ET.ParseError as e:
                    print(f"⚠️  Could not parse {xml_file}: {e}")
        
        return results_summary
    
    def generate_test_report(self, coverage_percentage=0.0):
        """Generate comprehensive test report."""
        print("\n📋 Generating test report...")
        
        results_summary = self.parse_test_results()
        
        report = {
            'timestamp': datetime.now().isoformat(),
            'duration': self.end_time - self.start_time if self.end_time and self.start_time else 0,
            'coverage_percentage': coverage_percentage,
            'results_summary': results_summary,
            'test_results': self.test_results,
            'environment': {
                'python_version': sys.version,
                'platform': sys.platform,
                'project_root': str(self.project_root)
            }
        }
        
        # Save JSON report
        report_file = self.project_root / 'test_reports' / 'test_report.json'
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        # Generate HTML report
        self.generate_html_report(report)
        
        print(f"📄 Test report saved to: {report_file}")
        return report
    
    def generate_html_report(self, report):
        """Generate HTML test report."""
        html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Connect by Snash - Test Report</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }}
        .container {{ max-width: 1200px; margin: 0 auto; background: white; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 8px 8px 0 0; }}
        .header h1 {{ margin: 0; font-size: 2.5em; }}
        .header p {{ margin: 10px 0 0 0; opacity: 0.9; }}
        .content {{ padding: 30px; }}
        .metrics {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin-bottom: 30px; }}
        .metric {{ background: #f8f9fa; padding: 20px; border-radius: 8px; text-align: center; border-left: 4px solid #007bff; }}
        .metric.success {{ border-left-color: #28a745; }}
        .metric.warning {{ border-left-color: #ffc107; }}
        .metric.danger {{ border-left-color: #dc3545; }}
        .metric h3 {{ margin: 0 0 10px 0; color: #333; }}
        .metric .value {{ font-size: 2em; font-weight: bold; color: #007bff; }}
        .metric.success .value {{ color: #28a745; }}
        .metric.warning .value {{ color: #ffc107; }}
        .metric.danger .value {{ color: #dc3545; }}
        .suite-results {{ margin-top: 30px; }}
        .suite {{ background: #f8f9fa; margin-bottom: 20px; border-radius: 8px; overflow: hidden; }}
        .suite-header {{ background: #e9ecef; padding: 15px 20px; font-weight: bold; }}
        .suite-content {{ padding: 20px; }}
        .suite-stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 15px; }}
        .suite-stat {{ text-align: center; }}
        .suite-stat .label {{ font-size: 0.9em; color: #666; }}
        .suite-stat .value {{ font-size: 1.5em; font-weight: bold; margin-top: 5px; }}
        .passed {{ color: #28a745; }}
        .failed {{ color: #dc3545; }}
        .skipped {{ color: #ffc107; }}
        .footer {{ background: #f8f9fa; padding: 20px; text-align: center; color: #666; border-radius: 0 0 8px 8px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🚀 Connect by Snash</h1>
            <p>Test Report - {report['timestamp']}</p>
        </div>
        
        <div class="content">
            <div class="metrics">
                <div class="metric {'success' if report['results_summary']['failed_tests'] == 0 else 'danger'}">
                    <h3>Total Tests</h3>
                    <div class="value">{report['results_summary']['total_tests']}</div>
                </div>
                
                <div class="metric success">
                    <h3>Passed</h3>
                    <div class="value">{report['results_summary']['passed_tests']}</div>
                </div>
                
                <div class="metric {'success' if report['results_summary']['failed_tests'] == 0 else 'danger'}">
                    <h3>Failed</h3>
                    <div class="value">{report['results_summary']['failed_tests']}</div>
                </div>
                
                <div class="metric {'success' if report['coverage_percentage'] >= 85 else 'warning' if report['coverage_percentage'] >= 70 else 'danger'}">
                    <h3>Coverage</h3>
                    <div class="value">{report['coverage_percentage']:.1f}%</div>
                </div>
                
                <div class="metric">
                    <h3>Duration</h3>
                    <div class="value">{report['duration']:.1f}s</div>
                </div>
            </div>
            
            <div class="suite-results">
                <h2>Test Suite Results</h2>
"""
        
        for suite_name, suite_data in report['results_summary']['test_suites'].items():
            html_content += f"""
                <div class="suite">
                    <div class="suite-header">
                        {suite_name.title()} Tests
                    </div>
                    <div class="suite-content">
                        <div class="suite-stats">
                            <div class="suite-stat">
                                <div class="label">Total</div>
                                <div class="value">{suite_data['tests']}</div>
                            </div>
                            <div class="suite-stat">
                                <div class="label">Passed</div>
                                <div class="value passed">{suite_data['passed']}</div>
                            </div>
                            <div class="suite-stat">
                                <div class="label">Failed</div>
                                <div class="value failed">{suite_data['failures']}</div>
                            </div>
                            <div class="suite-stat">
                                <div class="label">Errors</div>
                                <div class="value failed">{suite_data['errors']}</div>
                            </div>
                            <div class="suite-stat">
                                <div class="label">Skipped</div>
                                <div class="value skipped">{suite_data['skipped']}</div>
                            </div>
                            <div class="suite-stat">
                                <div class="label">Time</div>
                                <div class="value">{suite_data['time']:.2f}s</div>
                            </div>
                        </div>
                    </div>
                </div>
"""
        
        html_content += """
            </div>
        </div>
        
        <div class="footer">
            <p>Generated by Connect by Snash Test Runner</p>
        </div>
    </div>
</body>
</html>
"""
        
        html_file = self.project_root / 'test_reports' / 'test_report.html'
        with open(html_file, 'w') as f:
            f.write(html_content)
    
    def print_summary(self, report):
        """Print test execution summary."""
        print("\n" + "="*80)
        print("🎯 TEST EXECUTION SUMMARY")
        print("="*80)
        
        results = report['results_summary']
        
        print(f"📊 Total Tests: {results['total_tests']}")
        print(f"✅ Passed: {results['passed_tests']}")
        print(f"❌ Failed: {results['failed_tests']}")
        print(f"⚠️  Errors: {results['error_tests']}")
        print(f"⏭️  Skipped: {results['skipped_tests']}")
        print(f"📈 Coverage: {report['coverage_percentage']:.1f}%")
        print(f"⏱️  Duration: {report['duration']:.1f}s")
        
        print("\n📋 Suite Breakdown:")
        for suite_name, suite_data in results['test_suites'].items():
            status = "✅" if suite_data['failures'] == 0 and suite_data['errors'] == 0 else "❌"
            print(f"  {status} {suite_name.title()}: {suite_data['passed']}/{suite_data['tests']} passed")
        
        overall_success = results['failed_tests'] == 0 and results['error_tests'] == 0
        coverage_good = report['coverage_percentage'] >= 85
        
        print("\n🏆 OVERALL RESULT:")
        if overall_success and coverage_good:
            print("✅ ALL TESTS PASSED WITH GOOD COVERAGE!")
        elif overall_success:
            print("⚠️  TESTS PASSED BUT COVERAGE IS LOW")
        else:
            print("❌ SOME TESTS FAILED")
        
        print("="*80)
    
    def run_all_tests(self, suites=None, verbose=False, skip_quality=False):
        """Run all test suites."""
        self.start_time = time.time()
        
        print("🚀 Starting Connect by Snash Test Suite")
        print(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # Setup environment
        self.setup_environment()
        
        # Default to all suites if none specified
        if suites is None:
            suites = ['unit', 'integration', 'performance', 'security']
        
        # Run code quality checks first (unless skipped)
        if not skip_quality:
            self.run_linting_and_formatting()
        
        # Run test suites
        suite_results = {}
        
        if 'unit' in suites:
            suite_results['unit'] = self.run_unit_tests(verbose)
        
        if 'integration' in suites:
            suite_results['integration'] = self.run_integration_tests(verbose)
        
        if 'performance' in suites:
            suite_results['performance'] = self.run_performance_tests(verbose)
        
        if 'security' in suites:
            suite_results['security'] = self.run_security_tests(verbose)
        
        # Generate coverage report
        coverage_percentage = self.generate_coverage_report()
        
        self.end_time = time.time()
        
        # Generate comprehensive report
        report = self.generate_test_report(coverage_percentage)
        
        # Print summary
        self.print_summary(report)
        
        # Return overall success status
        all_passed = all(suite_results.values())
        return all_passed, report


def main():
    """Main entry point for test runner."""
    parser = argparse.ArgumentParser(
        description='Connect by Snash Test Runner',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run_tests.py                    # Run all tests
  python run_tests.py --suites unit      # Run only unit tests
  python run_tests.py --verbose          # Run with verbose output
  python run_tests.py --skip-quality     # Skip code quality checks
  python run_tests.py --suites unit integration --verbose
"""
    )
    
    parser.add_argument(
        '--suites',
        nargs='+',
        choices=['unit', 'integration', 'performance', 'security'],
        help='Test suites to run (default: all)'
    )
    
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose output'
    )
    
    parser.add_argument(
        '--skip-quality',
        action='store_true',
        help='Skip code quality checks'
    )
    
    parser.add_argument(
        '--ci',
        action='store_true',
        help='CI mode - exit with non-zero code on failure'
    )
    
    args = parser.parse_args()
    
    # Create and run test runner
    runner = TestRunner()
    
    try:
        success, report = runner.run_all_tests(
            suites=args.suites,
            verbose=args.verbose,
            skip_quality=args.skip_quality
        )
        
        # Exit with appropriate code for CI
        if args.ci:
            sys.exit(0 if success else 1)
        
        return success
        
    except KeyboardInterrupt:
        print("\n⚠️  Test execution interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n💥 Test execution failed with error: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()