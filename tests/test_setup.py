"""
Basic setup tests to verify installation and configuration.
"""

import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))


def test_imports():
    """Test that all modules can be imported."""
    try:
        import database
        import reddit_client
        import sentiment_analyzer
        import scorer
        import notifier
        import main
        print("✓ All modules imported successfully")
        return True
    except ImportError as e:
        print(f"✗ Import error: {e}")
        return False


def test_dependencies():
    """Test that required dependencies are installed."""
    required = [
        'praw',
        'vaderSentiment',
        'nltk',
        'yaml',
        'dotenv',
        'apscheduler'
    ]

    missing = []
    for package in required:
        try:
            if package == 'yaml':
                __import__('yaml')
            elif package == 'dotenv':
                __import__('dotenv')
            else:
                __import__(package)
            print(f"✓ {package}")
        except ImportError:
            print(f"✗ {package} - MISSING")
            missing.append(package)

    if missing:
        print(f"\nMissing packages: {', '.join(missing)}")
        print("Run: pip install -r requirements.txt")
        return False

    return True


def test_files():
    """Test that required files exist."""
    base_dir = Path(__file__).parent.parent

    required_files = [
        'config/config.yaml',
        'requirements.txt',
        'README.md',
        '.env.example'
    ]

    all_exist = True
    for file_path in required_files:
        full_path = base_dir / file_path
        if full_path.exists():
            print(f"✓ {file_path}")
        else:
            print(f"✗ {file_path} - NOT FOUND")
            all_exist = False

    # Check .env separately (warn if missing)
    env_path = base_dir / '.env'
    if env_path.exists():
        print(f"✓ .env")
    else:
        print(f"⚠ .env - Create from .env.example")

    return all_exist


if __name__ == "__main__":
    print("=" * 60)
    print("Testing r/frugalmalefashion Bot Setup")
    print("=" * 60)

    print("\n1. Testing Dependencies:")
    print("-" * 60)
    deps_ok = test_dependencies()

    print("\n2. Testing Required Files:")
    print("-" * 60)
    files_ok = test_files()

    print("\n3. Testing Module Imports:")
    print("-" * 60)
    imports_ok = test_imports()

    print("\n" + "=" * 60)
    if deps_ok and files_ok and imports_ok:
        print("✓ All tests passed! Bot is ready to run.")
        print("\nNext steps:")
        print("1. Copy .env.example to .env and configure it")
        print("2. Run: python src/main.py")
    else:
        print("✗ Some tests failed. Please fix the issues above.")
        sys.exit(1)
    print("=" * 60)
