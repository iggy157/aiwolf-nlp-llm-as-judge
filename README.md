# LLM as Judge

LLM as Judge is a framework for implementing a pattern where Large Language Models (LLMs) act as judges to evaluate content, responses, or code based on defined criteria. This project provides a complete solution with API endpoints, Azure deployment support, and configurable judge assemblies.

## Features

- **Judge Orchestration**: Create and manage multiple judges with different evaluation criteria
- **Assembly System**: Group judges into assemblies for comprehensive evaluations
- **FastAPI Backend**: RESTful API for managing judges and performing evaluations
- **Azure Integration**: Built-in support for Azure Cognitive Services, Cosmos DB, and Container Apps
- **Statistical Analysis**: Includes plugins for statistical analysis and data operations
- **Infrastructure as Code**: Terraform support for easy deployment to Azure

## Architecture

The system consists of:

1. **Judges**: Individual LLM instances configured with specific evaluation criteria
2. **Assemblies**: Collections of judges that work together to provide comprehensive evaluations
3. **API Layer**: FastAPI application for managing judges and assemblies, and processing evaluation requests
4. **Storage Layer**: Azure Cosmos DB for storing judge configurations and evaluation results
5. **Plugins**: Extensions for statistical analysis, data processing, and other functions

## Judge Visualization

The LLM as Judge framework offers two distinct visual approaches:

### Judge Assembly

This approach groups multiple specialized judges into assemblies that handle different evaluation criteria. It promotes modularity, allowing tailored assemblies for various tasks.

![Judge Assembly Diagram](.static/judge_assembly.png)

### Super Judge

The Super Judge model centralizes the evaluation process within a single, advanced judge. It streamlines management while integrating multiple evaluation strategies.

![Super Judge Diagram](.static/super_judge.png)

Each approach presents unique advantages. The Judge Assembly enables flexible scalability and specialization, whereas the Super Judge focuses on simplicity and unified decision-making.

## Getting Started

### Prerequisites

- Python 3.12 or higher
- Poetry for dependency management
- Azure account with necessary permissions
- Azure CLI installed
- Terraform installed

### Local Setup

1. Clone the repository:

```
git clone https://github.com/your-username/llm-as-judge.git
cd llm-as-judge
```

2. Configure the environment:

```
./configuration/conf-env.ps1
```

3. Run linters to verify code quality:

```
./configuration/linters.ps1
```

4. Export requirements (if needed):

```
./configuration/export-requirements.ps1
```

## Provisioning Infrastructure with Terraform

### Authentication

Login to your Azure account:

```
az login
```

### Configuration

1. Create a `terraform.tfvars` file based on the sample:

```
cp terraform.tfvars.sample terraform.tfvars
```

2. Edit the `terraform.tfvars` file with your subscription and tenant IDs:

```
subscription_id = "your-subscription-id"
tenant_id       = "your-tenant-id"
```

### Deployment

1. Initialize Terraform:

```
terraform init
```

2. Create an execution plan:

```
terraform plan -out=tfplan
```

3. Apply the configuration:

```
terraform apply -var-file="terraform.tfvars"
```

### Updating Existing Resources

To import existing resources into Terraform state:

```
./configuration/update-tf.ps1
```

## Using the API

The API provides several endpoints for managing judges and performing evaluations:

### Judge Configuration

- `GET /list-judges` - List all judges
- `POST /create-judge` - Create a new judge
- `PUT /update-judge/{judge_id}` - Update an existing judge
- `DELETE /delete-judge/{judge_id}` - Delete a judge

### Assembly Configuration

- `GET /list-assemblies` - List all judge assemblies
- `POST /create-assembly` - Create a new assembly
- `PUT /update-assembly/{assembly_id}` - Update an existing assembly
- `DELETE /delete-assembly/{assembly_id}` - Delete an assembly

### Judge Execution

- `POST /evaluate` - Execute a judging evaluation

### Example Evaluation Request

```json
{
  "id": "assembly_id",
  "prompt": "The content to evaluate",
  "method": "assembly"
}
```

## Development

### Project Structure

- `src/app/` - Main application code
  - `judges.py` - Judge implementation and orchestration
  - `main.py` - FastAPI application
  - `plugins/` - Additional functionality plugins
  - `schemas/` - Data models and validation
- `src/tests/` - Test cases
- `configuration/` - Setup and configuration scripts
- `terraform.tf` - Infrastructure as code

### Running Tests

```
cd src
poetry run pytest
```

## Werewolf Game Log Evaluation

This project includes a specialized module for evaluating werewolf (Mafia) game conversation logs using multiple LLMs (OpenAI, Claude, Gemini).

### Evaluation Criteria

The evaluator assesses game conversations on four key aspects:

| Criterion | Description |
|-----------|-------------|
| **Topic Transition** (トピック遷移) | Whether topics transition appropriately without getting stuck on a single subject |
| **New Proposals** (新提案・新観点) | Whether new proposals or perspectives emerge during the discussion |
| **Addressing Others** (話しかけ) | Whether players actively address and engage with other players |
| **Response Quality** (受け答え) | Whether players respond appropriately when addressed |

### API Key Configuration

To use the werewolf log evaluator, you need API keys for at least one LLM provider.

#### Setting Up API Keys

1. Copy the example environment file:

```bash
cd src
cp .env.example .env
```

2. Edit `.env` and add your API keys:

```env
# OpenAI (https://platform.openai.com/api-keys)
OPENAI_API_KEY=sk-your-openai-api-key-here
OPENAI_MODEL=gpt-4o

# Anthropic Claude (https://console.anthropic.com/settings/keys)
ANTHROPIC_API_KEY=sk-ant-your-anthropic-api-key-here
ANTHROPIC_MODEL=claude-sonnet-4-20250514

# Google Gemini (https://aistudio.google.com/app/apikey)
GOOGLE_API_KEY=your-google-api-key-here
GEMINI_MODEL=gemini-1.5-pro
```

#### API Key Sources

| Provider | Get API Key | Documentation |
|----------|-------------|---------------|
| OpenAI | [platform.openai.com/api-keys](https://platform.openai.com/api-keys) | [OpenAI Docs](https://platform.openai.com/docs) |
| Anthropic | [console.anthropic.com/settings/keys](https://console.anthropic.com/settings/keys) | [Anthropic Docs](https://docs.anthropic.com) |
| Google | [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey) | [Gemini Docs](https://ai.google.dev/docs) |

### Prompt Configuration

Evaluation prompts are defined in `src/app/werewolf_evaluator/prompts.py`. You can customize:

- **System Prompt**: The base instruction given to all LLMs (`SYSTEM_PROMPT`)
- **Criterion Prompts**: Individual prompts for each evaluation criterion (`EVALUATION_PROMPTS`)

Example prompt structure:

```python
EVALUATION_PROMPTS = {
    "topic_transition": {
        "name": "トピック遷移",
        "description": "...",
        "prompt": """... {conversation} ..."""
    },
    # ... other criteria
}
```

### Running the Evaluator

#### Install Dependencies

```bash
cd src
poetry install
```

#### Command Line Usage

```bash
# Evaluate all log files in the logs directory
python -m app.werewolf_evaluator.cli ../logs/*.log

# Evaluate a single file and save results to JSON
python -m app.werewolf_evaluator.cli ../logs/sample_claude.log --output results.json

# Use only specific LLMs
python -m app.werewolf_evaluator.cli ../logs/*.log --models openai claude

# Evaluate specific criteria only
python -m app.werewolf_evaluator.cli ../logs/*.log --criteria topic_transition response_quality

# List available criteria
python -m app.werewolf_evaluator.cli --list-criteria
```

#### Programmatic Usage

```python
import asyncio
from app.werewolf_evaluator import WerewolfLogEvaluator

async def main():
    evaluator = WerewolfLogEvaluator()
    result = await evaluator.evaluate_log("../logs/sample_claude.log")
    evaluator.print_summary(result)
    evaluator.save_results(result, "results.json")

asyncio.run(main())
```

### Log File Format

The evaluator expects CSV-formatted log files with the following structure:

```csv
day,message_type,speaker_id,target/turn,content,extra_fields...
0,status,1,WEREWOLF,ALIVE,agent_name,character_name
0,talk,0,0,5,Hello everyone! I am the seer...
0,divine,5,2,HUMAN
1,vote,1,3
1,execute,3,VILLAGER
```

Supported message types: `status`, `talk`, `divine`, `vote`, `execute`, `attack`, `attackVote`, `result`

### Output Format

Results are saved as JSON with the following structure:

```json
{
    "log_path": "path/to/log.log",
    "game_summary": {
        "total_days": 3,
        "total_talks": 42,
        "players": {...}
    },
    "model_results": [
        {
            "model_name": "OpenAI (gpt-4o)",
            "average_score": 4.25,
            "criteria_results": {
                "topic_transition": {
                    "score": 4,
                    "reasoning": "...",
                    "examples": [...],
                    "suggestions": "..."
                }
            }
        }
    ]
}
```

## Contributing

This project welcomes contributions and suggestions.  Most contributions require you to agree to a
Contributor License Agreement (CLA) declaring that you have the right to, and actually do, grant us
the rights to use your contribution. For details, visit https://cla.opensource.microsoft.com.

When you submit a pull request, a CLA bot will automatically determine whether you need to provide
a CLA and decorate the PR appropriately (e.g., status check, comment). Simply follow the instructions
provided by the bot. You will only need to do this once across all repos using our CLA.

This project has adopted the [Microsoft Open Source Code of Conduct](https://opensource.microsoft.com/codeofconduct/).
For more information see the [Code of Conduct FAQ](https://opensource.microsoft.com/codeofconduct/faq/) or
contact [opencode@microsoft.com](mailto:opencode@microsoft.com) with any additional questions or comments.

## Trademarks

This project may contain trademarks or logos for projects, products, or services. Authorized use of Microsoft 
trademarks or logos is subject to and must follow 
[Microsoft's Trademark & Brand Guidelines](https://www.microsoft.com/en-us/legal/intellectualproperty/trademarks/usage/general).
Use of Microsoft trademarks or logos in modified versions of this project must not cause confusion or imply Microsoft sponsorship.
Any use of third-party trademarks or logos are subject to those third-party's policies.
