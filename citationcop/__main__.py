"""Local launch entry point, no frontend compilation needed."""
import argparse
import uvicorn

def main():
    parser=argparse.ArgumentParser(description="Run CitationCop on your local machine")
    parser.add_argument("--port",type=int,default=8000)
    args=parser.parse_args()
    from .app import create_app
    print(f"CitationCop: http://127.0.0.1:{args.port} | Ctrl+C to stop")
    uvicorn.run(create_app(),host="127.0.0.1",port=args.port,log_level="info")

if __name__=="__main__": main()
