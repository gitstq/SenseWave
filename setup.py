#!/usr/bin/env python3
"""Setup script for SenseWave."""

from setuptools import setup, find_packages

setup(
    name="sensewave",
    version="1.0.0",
    description="Lightweight WiFi Spatial Intelligence Sensing Engine",
    long_description=open("README.md", encoding="utf-8").read() if __import__('os').path.exists("README.md") else "",
    long_description_content_type="text/markdown",
    author="SenseWave Team",
    license="MIT",
    python_requires=">=3.8",
    packages=find_packages(),
    entry_points={
        "console_scripts": [
            "sensewave=sensewave.cli:main",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: System :: Monitoring",
        "Topic :: Scientific/Engineering",
        "Environment :: Console",
        "Operating System :: OS Independent",
    ],
)
