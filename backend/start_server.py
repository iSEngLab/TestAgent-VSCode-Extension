#!/usr/bin/env python3
"""
TestAgent v2.0 server launcher.
"""

import sys
import os
import subprocess
import argparse
from pathlib import Path

def check_dependencies():
    """Check required dependencies are installed."""
    required_packages = [
        'fastapi',
        'uvicorn',
        'websockets',
        'pydantic',
        'requests'
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package)
        except ImportError:
            missing_packages.append(package)
    
    if missing_packages:
        print("❌ Missing dependencies:")
        for package in missing_packages:
            print(f"   - {package}")
        print("\nInstall with:")
        print(f"pip install {' '.join(missing_packages)}")
        return False
    
    return True

def check_neo4j_connection(url, username, password):
    """Check the Neo4j connection."""
    try:
        from neo4j import GraphDatabase
        driver = GraphDatabase.driver(url, auth=(username, password))
        with driver.session() as session:
            session.run("RETURN 1")
        driver.close()
        print("✅ Neo4j connection OK")
        return True
    except Exception as e:
        print(f"❌ Neo4j connection failed: {e}")
        return False

def create_directories():
    """Create required directories."""
    directories = [
        "result/stream",
        "result/report",
        "log"
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
    
    print("✅ Directory structure created")

def start_server(host="0.0.0.0", port=8000, reload=False):
    """Start the FastAPI server."""
    try:
        import uvicorn
        print("🚀 Starting TestAgent server...")
        print(f"   Address: http://{host}:{port}")
        print(f"   WebSocket: ws://{host}:{port}/ws/{{task_id}}")
        print(f"   API docs: http://{host}:{port}/docs")
        print("   Demo page: open demo.html")
        print("\nPress Ctrl+C to stop the server")
        
        uvicorn.run(
            "main:app",
            host=host,
            port=port,
            reload=reload,
            log_level="info"
        )
    except KeyboardInterrupt:
        print("\n👋 Server stopped")
    except Exception as e:
        print(f"❌ Failed to start server: {e}")

def main():
    parser = argparse.ArgumentParser(description="TestAgent v2.0 server launcher")
    parser.add_argument("--host", default="0.0.0.0", help="Server host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8000, help="Server port (default: 8000)")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload (dev)")
    parser.add_argument("--check-neo4j", action="store_true", help="Check Neo4j connection")
    parser.add_argument("--neo4j-url", default="bolt://localhost:7687", help="Neo4j URL")
    parser.add_argument("--neo4j-user", default="neo4j", help="Neo4j username")
    parser.add_argument("--neo4j-password", default="123456", help="Neo4j password")
    
    args = parser.parse_args()
    
    print("🧪 TestAgent v2.0 - Automated unit test generation system")
    print("=" * 50)
    
    # Check dependencies
    print("🔍 Checking dependencies...")
    if not check_dependencies():
        sys.exit(1)
    
    # Create directories
    print("📁 Creating directories...")
    create_directories()
    
    # Check Neo4j connection (optional)
    if args.check_neo4j:
        print("🔗 Checking Neo4j connection...")
        if not check_neo4j_connection(args.neo4j_url, args.neo4j_user, args.neo4j_password):
            print("⚠️  Neo4j connection failed, but the server will still start")
    
    # Start server
    start_server(args.host, args.port, args.reload)

if __name__ == "__main__":
    main()
