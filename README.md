# Multi-Agent Data Science System

A powerful multi-agent system designed to automate data science workflows using specialized AI agents. This system integrates multiple sub-agents to handle different aspects of data processing, analysis, and machine learning.

## Architecture

The system is composed of several specialized sub-agents:

- **Analytics Agent**: Handles general data analysis and insights generation.
- **BigQuery Agent**: Specializes in querying and interacting with Google BigQuery data warehouses.
- **BQML Agent**: Manages BigQuery Machine Learning (BQML) tasks for training and deploying models directly within BigQuery.

## Features

- **Automated Workflows**: Seamlessly connect different agents to perform complex data science tasks.
- **Jupyter Integration**: Executes generated code and analysis in a controlled Jupyter environment.
- **Extensible Tools**: Each agent is equipped with specific tools tailored to its domain (e.g., SQL generation, statistical analysis).

## Setup

1. Clone the repository.
2. Create a virtual environment and install dependencies.
3. Configure your environment variables in a `.env` file (e.g., API keys for the LLM, BigQuery project IDs, Jupyter tokens).
   - Ensure you set up `QWEN_FLASH_KEY` (or your preferred LLM provider key) and GCP credentials.
4. Run the main agent orchestrator.

## Usage

*Documentation on how to run specific workflows and agents will be added here.*
