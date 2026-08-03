from setuptools import find_packages, setup

setup(
    name="sdlc-platform",
    version="0.1.0",
    description="An agent that automates the software development lifecycle",
    author="Satyajit Samal",
    license="",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    python_requires=">=3.10",
    install_requires=[
        "fastapi",
        "uvicorn",
        "langgraph",
        "langchain-core",
        "langchain-groq",
        "langchain-google-genai",
        "upstash-redis",
        "loguru",
        "python-dotenv",
        "pydantic",
    ],
)
