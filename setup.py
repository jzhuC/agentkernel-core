from setuptools import find_packages, setup


setup(
    name="agentrun",
    version="0.1.0",
    description="Local-first checkpointing and replay for long-running AI agent tasks",
    long_description=open("README.md", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    python_requires=">=3.10",
    packages=find_packages("src"),
    package_dir={"": "src"},
    install_requires=["PyYAML>=5.4"],
    entry_points={"console_scripts": ["agentrun=agentrun.cli:main"]},
    keywords=["agents", "workflow", "checkpoint", "replay", "mcp", "automation"],
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3 :: Only",
        "Topic :: Software Development :: Testing",
    ],
)
