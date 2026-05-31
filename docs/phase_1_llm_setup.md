# Phase 1: LLM Setup - Implementation Guide

**Goal**: Set up LLM calling infrastructure supporting both OpenAI and Chomsky providers

**Duration**: 1-2 days

**Status**: ✅ Complete and Tested

---

## Overview

This phase creates a clean abstraction layer for LLM calls that:
- Supports multiple providers (OpenAI, Chomsky) with unified interface
- Uses LangChain message format (HumanMessage, AIMessage) throughout
- Handles provider-specific conversions internally
- Provides simple 3-attempt retry logic for transient failures
- Loads configuration from YAML + environment variables

---

## Architecture

### Message Flow

**State → Provider → API → Response**

```
LangGraph State:
  messages: [HumanMessage("Find Python jobs"), AIMessage("I'll help...")]
  
OpenAI Provider:
  → Pass messages directly to ChatOpenAI.invoke()
  → Returns AIMessage object
  
Chomsky Provider:
  → Convert LangChain messages → dict format
  → Fetch IAF token for authentication
  → Call Chomsky Gateway API
  → Parse response string → wrap in AIMessage
  → Returns AIMessage object
```

### Key Design Decisions

1. **State Format**: LangChain message objects (HumanMessage, AIMessage, SystemMessage)
2. **Output Format**: Both providers return AIMessage objects for consistency
3. **Configuration**: YAML for settings, .env for secrets (OpenAI only)
4. **Retry Logic**: Simple 3-attempt retry for both providers (no exponential backoff)
5. **Model Selection**: Agent configs use generic models, Chomsky uses provider-specific model
6. **No Vision Support**: Simpler MVP, can add later

---

## Implementation

### 1. Base LLM Provider (`src/llm/base_llm_provider.py`)

Abstract interface defining what all providers must implement.

**Key Methods**:
- `__init__(model, temperature, max_tokens)` - Initialize with common parameters
- `generate_response(messages: List[BaseMessage]) -> AIMessage` - Abstract method
- `health_check() -> bool` - Abstract method

**Why it's simple**: Only 2 abstract methods, minimal overhead.

---

### 2. Chomsky Provider (`src/llm/chomsky_provider.py`)

Chomsky Gateway integration with eBay internal authentication.

**Configuration**:
```python
IAF_TOKEN_URL = "https://dcputilityexecutorsvc.vip.qa.ebay.com/dcp/executor/v1/apis/utilities/62f4a6871cb7d52b85a91429/run"
GATEWAY_URL = "https://chomskygw.vip.qa.ebay.com/api/v1/genai"
ENDPOINT = "https://api.openai.com/v1/chat/completions"
```

**Key Implementation Details**:

#### IAF Token Fetching
```python
def _get_iaf_token(self) -> str:
    headers = {"Content-type": "application/json"}
    body = {"appName": "chomskygw"}
    
    for attempt in range(3):
        try:
            response = requests.post(
                self.IAF_TOKEN_URL,
                headers=headers,
                json=body,
                verify=False,
                timeout=30
            )
            if response.status_code in [200, 201]:
                return response.json()["outputData"]["appToken"]
        except Exception as e:
            if attempt == 2:
                raise Exception(f"Failed to get IAF token: {e}")
```

**Important**: 
- Must include `Content-type: application/json` header
- Accept both 200 and 201 status codes
- 3 retry attempts with simple loop (no exponential backoff)

#### Message Conversion
```python
def _convert_to_dicts(self, messages: List[BaseMessage]) -> List[Dict[str, str]]:
    result = []
    for msg in messages:
        if isinstance(msg, HumanMessage):
            result.append({"role": "user", "content": msg.content})
        elif isinstance(msg, AIMessage):
            result.append({"role": "assistant", "content": msg.content})
        elif isinstance(msg, SystemMessage):
            result.append({"role": "system", "content": msg.content})
    return result
```

**Why**: Chomsky API expects dict format, not LangChain objects.

#### Reasoning Model Detection

**Critical**: GPT-5 and o-series models require `max_completion_tokens` instead of `max_tokens`.

```python
def _is_reasoning_model(self) -> bool:
    reasoning_indicators = ["gpt-5", "o1-", "o3-", "o4-"]
    return any(indicator in self.model.lower() for indicator in reasoning_indicators)

# In generate_response():
if self._is_reasoning_model():
    body["max_completion_tokens"] = self.max_tokens
else:
    body["max_tokens"] = self.max_tokens
```

**Error if not handled**:
```
400 Bad Request: Unsupported parameter: 'max_tokens' is not supported with this model.
Use 'max_completion_tokens' instead.
```

#### Gateway Call
```python
headers = {
    "Authorization": f"Bearer {iaf_token}",
    "Content-type": "application/json",
    "X-TARGET-PATH": self.ENDPOINT,
    "X-EBAY-CHOMSKY-MODEL-NAME": self.model
}

response = requests.post(
    self.GATEWAY_URL,
    headers=headers,
    json=body,
    verify=False,
    timeout=60
)
```

**Important**: 
- `X-TARGET-PATH` must be full OpenAI-style endpoint
- `X-EBAY-CHOMSKY-MODEL-NAME` contains the actual model name
- Gateway URL ends with `/genai` not `/gateway`

#### Response Parsing
```python
content = response.json()["choices"][0]["message"]["content"]
return AIMessage(content=content)
```

---

### 3. OpenAI Provider (`src/llm/openai_provider.py`)

OpenAI integration using LangChain SDK.

**Implementation**:
```python
from langchain_openai import ChatOpenAI

def __init__(self, model: str, api_key: str, temperature: float, max_tokens: int):
    self.llm = ChatOpenAI(
        model=model,
        api_key=api_key,
        temperature=temperature,
        max_tokens=max_tokens
    )

def generate_response(self, messages: List[BaseMessage]) -> AIMessage:
    for attempt in range(3):
        try:
            response = self.llm.invoke(messages)  # Already returns AIMessage
            return response
        except Exception as e:
            if attempt == 2:
                raise
            # Check if retryable
            error_str = str(e).lower()
            retryable = any(err in error_str for err in [
                "timeout", "503", "502", "429", "500", "connection"
            ])
            if not retryable:
                raise
```

**Why it's simple**: 
- No message conversion needed (LangChain native)
- SDK handles most of the complexity
- Returns AIMessage directly

---

### 4. LLM Factory (`src/llm/llm_factory.py`)

Creates provider instances based on configuration.

**Important Implementation Detail**:

```python
def create_provider(provider_name=None, agent_name="orchestrator"):
    config = get_config()
    agent_config = config.get_agent_config(agent_name)
    
    # Get common parameters from agent config
    temperature = agent_config.get("temperature", 0.5)
    max_tokens = agent_config.get("max_tokens", 2000)
    
    if provider_name == "openai":
        # Use agent's model for OpenAI
        model = agent_config.get("model")
        api_key = config.get_openai_api_key()
        return OpenAIProvider(model, api_key, temperature, max_tokens)
    
    elif provider_name == "chomsky":
        # Use Chomsky default model (not agent's model)
        chomsky_config = config.get_chomsky_config()
        model = chomsky_config.get("default_model")
        return ChomskyProvider(model, temperature, max_tokens)
```

**Why this matters**: 
- OpenAI: Uses agent's model (e.g., `gpt-4o-mini` from orchestrator config)
- Chomsky: Uses provider default (e.g., `azure-chat-completions-gpt-5-2-2025-12-11-sandbox`)
- This is because Chomsky models have specific naming conventions that differ from generic model names

---

### 5. Config Loader (`src/utils/config_loader.py`)

Manages configuration from YAML + environment variables.

**Simple dict-based approach** (no Pydantic for compactness):

```python
class ConfigLoader:
    def __init__(self, config_path=None):
        load_dotenv()  # Load .env file
        
        if config_path is None:
            project_root = Path(__file__).parent.parent.parent
            config_path = project_root / "config" / "settings.yaml"
        
        self.config = yaml.safe_load(open(config_path))
    
    def get_llm_provider(self) -> str:
        return os.getenv("LLM_PROVIDER", self.config["llm"]["provider"])
    
    def get_agent_config(self, agent_name: str) -> dict:
        return self.config["agents"][agent_name]
```

**Singleton pattern**:
```python
_config_instance = None

def get_config() -> ConfigLoader:
    global _config_instance
    if _config_instance is None:
        _config_instance = ConfigLoader()
    return _config_instance
```

---

## Configuration Files

### `config/settings.yaml`

```yaml
llm:
  provider: openai
  fallback_provider: chomsky
  
  openai:
    default_model: gpt-4o-mini
    max_retries: 3
    timeout: 60
    
  chomsky:
    default_model: azure-chat-completions-gpt-5-2-2025-12-11-sandbox
    max_retries: 3
    timeout: 60

agents:
  orchestrator:
    model: gpt-4o-mini
    temperature: 0.3
    max_tokens: 2000
  
  job_finder:
    model: gpt-4o-mini
    temperature: 0.2
    max_tokens: 3000
```

### `.env`

```bash
OPENAI_API_KEY=sk-...
# Chomsky uses IAF token (no API key needed)
```

---

## Common Issues & Solutions

### Issue 1: IAF Token Fetch Fails

**Error**: `Failed to get IAF token after 3 attempts`

**Causes**:
- Wrong URL (must use the specific ID: `62f4a6871cb7d52b85a91429`)
- Missing `Content-type: application/json` header
- Not on eBay VPN

**Solution**:
```python
# Correct URL
IAF_TOKEN_URL = "https://dcputilityexecutorsvc.vip.qa.ebay.com/dcp/executor/v1/apis/utilities/62f4a6871cb7d52b85a91429/run"

# Must include header
headers = {"Content-type": "application/json"}
```

### Issue 2: Gateway Returns 404

**Error**: `Gateway returned status 404: Resource not found`

**Cause**: Wrong gateway endpoint

**Solution**:
```python
# Wrong
GATEWAY_URL = "https://chomskygw.vip.qa.ebay.com/api/v1/gateway"

# Correct
GATEWAY_URL = "https://chomskygw.vip.qa.ebay.com/api/v1/genai"
```

### Issue 3: Unsupported Parameter max_tokens

**Error**: `Unsupported parameter: 'max_tokens' is not supported with this model. Use 'max_completion_tokens' instead.`

**Cause**: GPT-5 and o-series models require different parameter name

**Solution**:
```python
def _is_reasoning_model(self) -> bool:
    return any(ind in self.model.lower() for ind in ["gpt-5", "o1-", "o3-", "o4-"])

# Use correct parameter based on model type
if self._is_reasoning_model():
    body["max_completion_tokens"] = self.max_tokens
else:
    body["max_tokens"] = self.max_tokens
```

### Issue 4: Module Import Errors

**Error**: `ModuleNotFoundError: No module named 'langchain_openai'`

**Cause**: Missing dependency

**Solution**:
```bash
pip install langchain-openai
```

---

## Testing

### Test Script: `tests/test_chomsky_manual.py`

```python
from langchain_core.messages import HumanMessage
from src.llm.llm_factory import LLMFactory

# Create Chomsky provider
llm = LLMFactory.create_provider(
    provider_name="chomsky",
    agent_name="orchestrator"
)

# Send test message
messages = [HumanMessage(content="Say 'Hello from Chomsky!' and nothing else.")]
response = llm.generate_response(messages)

print(f"Response: {response.content}")
print(f"Type: {type(response)}")
```

### Running Tests

```bash
conda activate llm_eval
python tests/test_chomsky_manual.py
```

### Expected Output

```
============================================================
Testing Chomsky Provider
============================================================

Creating Chomsky provider...
✓ Provider created
  Model: azure-chat-completions-gpt-5-2-2025-12-11-sandbox
  Temperature: 0.3
  Max tokens: 2000

Sending test message...
✓ Response received
  Type: AIMessage
  Content: Hello from Chomsky!

============================================================
✓ Chomsky provider test PASSED
============================================================
```

---

## Verification Checklist

After Phase 1 completion, verify:

- ✅ `.env` file created with OPENAI_API_KEY (or `.env.example` as template)
- ✅ `config/settings.yaml` has correct Chomsky model name
- ✅ All LLM provider files created in `src/llm/`
- ✅ Config loader created in `src/utils/`
- ✅ Chomsky provider fetches IAF token successfully
- ✅ Chomsky provider handles reasoning models (max_completion_tokens)
- ✅ Test script runs successfully and returns AIMessage
- ✅ Message format is LangChain objects throughout
- ✅ Test files organized in `tests/` folder

---

## Files Created

```
job_search_agent/
├── config/
│   ├── settings.yaml          # Updated with Chomsky model
│   └── prompts.yaml           # Blank (for Phase 3)
├── src/
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── base_llm_provider.py      # Abstract base class
│   │   ├── chomsky_provider.py       # Chomsky implementation
│   │   ├── openai_provider.py        # OpenAI implementation
│   │   └── llm_factory.py            # Provider factory
│   └── utils/
│       ├── __init__.py
│       └── config_loader.py          # Config management
├── tests/
│   ├── __init__.py
│   └── test_chomsky_manual.py        # Chomsky test script
├── .env.example                       # Environment template
└── requirements.txt                   # Dependencies
```

---

## Dependencies (requirements.txt)

```
langchain-core==0.3.78
langchain-openai==0.2.0
openai==1.50.0
pydantic==2.9.0
python-dotenv==1.0.1
pyyaml==6.0.2
requests==2.32.4
```

**Note**: Using `llm_eval` conda environment which has these packages already installed.

---

## Key Learnings

1. **Chomsky Gateway URL**: Must use `/genai` not `/gateway`
2. **IAF Token URL**: Requires specific utility ID in path
3. **Reasoning Models**: GPT-5/o-series need `max_completion_tokens`
4. **Model Selection**: Chomsky uses provider default, not agent config model
5. **Simple Retry**: 3 attempts is sufficient, no need for exponential backoff
6. **Message Format**: LangChain objects throughout, convert only for API calls
7. **Testing**: Test from project root, not from tests/ directory

---

## Next Steps

Once Phase 1 is complete:

1. **Proceed to Phase 2**: Database setup (SQLite + ChromaDB)
2. **Add prompt templates**: Populate `config/prompts.yaml`
3. **Create OpenAI test**: Similar test for OpenAI provider (optional)
4. **Test provider fallback**: Verify fallback logic works when primary fails

---

**Phase 1 Complete!** ✅

You now have a working LLM infrastructure supporting both OpenAI and Chomsky with:
- Unified interface (both return AIMessage)
- Proper error handling
- Model-specific parameter handling
- Simple retry logic
- Configuration management
- Tested and verified
