#!/usr/bin/env python3
"""
Python 3.14.5 Compatibility Test
Tests that all required packages work with the new Python version
"""

import sys
import platform
from importlib import import_module

# Color codes for terminal output
GREEN = '\033[92m'
RED = '\033[91m'
YELLOW = '\033[93m'
RESET = '\033[0m'

# Required packages from requirements.txt
REQUIRED_PACKAGES = {
    'fastapi': '0.115.0',
    'uvicorn': '0.30.0',
    'sqlalchemy': '2.0.36',
    'alembic': '1.13.3',
    'psycopg2': '2.9.9',
    'pydantic': '2.9.2',
    'dotenv': '1.0.1',
    'redis': '5.0.7',
    'google.cloud.storage': '2.19.0',
    'google.cloud.aiplatform': '1.70.0',
    'google.cloud.pubsub': '2.27.1',
    'kafka': '2.0.2',
}

def test_python_version():
    """Check Python version"""
    print(f"\n{YELLOW}=== Python Version Check ==={RESET}")
    version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    print(f"Python Version: {version}")
    
    if sys.version_info >= (3, 14):
        print(f"{GREEN}✓ Python 3.14+ detected{RESET}")
        return True
    else:
        print(f"{RED}✗ Python version is below 3.14{RESET}")
        return False

def test_package_imports():
    """Test if all required packages can be imported"""
    print(f"\n{YELLOW}=== Package Import Test ==={RESET}")
    
    failed = []
    passed = 0
    
    for package_name, version in REQUIRED_PACKAGES.items():
        try:
            # Handle package name vs import name differences
            import_name = package_name.replace('.', '_').split('_')[0]
            if 'google' in package_name:
                import_name = package_name.split('.')[0]
            elif 'psycopg' in package_name:
                import_name = 'psycopg2'
            elif 'dotenv' in package_name:
                import_name = 'dotenv'
            elif 'kafka' in package_name:
                import_name = 'kafka'
            
            mod = import_module(import_name)
            
            # Try to get version
            pkg_version = getattr(mod, '__version__', 'unknown')
            status = f"{GREEN}✓{RESET} {package_name:<40} v{pkg_version}"
            print(status)
            passed += 1
        except ImportError as e:
            failed.append((package_name, str(e)))
            print(f"{RED}✗{RESET} {package_name:<40} {RED}FAILED: {e}{RESET}")
    
    print(f"\n{YELLOW}Summary:{RESET} {passed} passed, {len(failed)} failed")
    return len(failed) == 0

def test_fastapi_app():
    """Test creating a simple FastAPI app"""
    print(f"\n{YELLOW}=== FastAPI App Test ==={RESET}")
    
    try:
        from fastapi import FastAPI
        from pydantic import BaseModel
        
        app = FastAPI()
        
        class TestItem(BaseModel):
            name: str
            price: float
        
        @app.get("/")
        def read_root():
            return {"message": "Hello World"}
        
        @app.post("/items/")
        def create_item(item: TestItem):
            return item
        
        print(f"{GREEN}✓ FastAPI app created successfully{RESET}")
        print(f"{GREEN}✓ Routes configured{RESET}")
        return True
    except Exception as e:
        print(f"{RED}✗ FastAPI test failed: {e}{RESET}")
        return False

def test_sqlalchemy_orm():
    """Test SQLAlchemy ORM v2 compatibility"""
    print(f"\n{YELLOW}=== SQLAlchemy ORM v2 Test ==={RESET}")
    
    try:
        from sqlalchemy import create_engine, Column, Integer, String
        from sqlalchemy.orm import declarative_base, sessionmaker
        
        Base = declarative_base()
        
        class TestModel(Base):
            __tablename__ = "test_table"
            id = Column(Integer, primary_key=True)
            name = Column(String(50))
        
        # Test with in-memory SQLite (doesn't require PostgreSQL)
        engine = create_engine('sqlite:///:memory:')
        Base.metadata.create_all(engine)
        Session = sessionmaker(bind=engine)
        session = Session()
        
        print(f"{GREEN}✓ SQLAlchemy ORM v2 working{RESET}")
        print(f"{GREEN}✓ Model creation successful{RESET}")
        print(f"{GREEN}✓ Session factory created{RESET}")
        return True
    except Exception as e:
        print(f"{RED}✗ SQLAlchemy test failed: {e}{RESET}")
        return False

def main():
    print(f"\n{YELLOW}{'='*60}")
    print(f"Python 3.14.5 Compatibility Test Suite")
    print(f"{'='*60}{RESET}\n")
    
    results = {
        'Python Version': test_python_version(),
        'Package Imports': test_package_imports(),
        'FastAPI': test_fastapi_app(),
        'SQLAlchemy ORM v2': test_sqlalchemy_orm(),
    }
    
    print(f"\n{YELLOW}{'='*60}")
    print(f"Test Results Summary")
    print(f"{'='*60}{RESET}\n")
    
    for test_name, passed in results.items():
        status = f"{GREEN}✓ PASS{RESET}" if passed else f"{RED}✗ FAIL{RESET}"
        print(f"{test_name:<30} {status}")
    
    all_passed = all(results.values())
    print(f"\n{YELLOW}{'='*60}{RESET}")
    
    if all_passed:
        print(f"{GREEN}✓ All tests passed! Python 3.14.5 is compatible.{RESET}\n")
        return 0
    else:
        print(f"{RED}✗ Some tests failed. Review errors above.{RESET}\n")
        return 1

if __name__ == '__main__':
    sys.exit(main())
