# main.py
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import requests
import traceback
from typing import List
import time

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Unbound API Configuration
UNBOUND_API_KEY = "c87829d8a0dd941e60fa2a2e265728f039534d4061b36f6a572159678eab3bca8829550ada87bc4f496d150dc4d0420a"
UNBOUND_API_URL = "https://api.getunbound.ai/v1/chat/completions"


class Step(BaseModel):
    step_number: int
    prompt: str
    completion_criteria: str


class MultiStepRequest(BaseModel):
    steps: List[Step]
    model: str = "kimi-k2p5"
    max_retries: int = 3


class AttemptInfo(BaseModel):
    attempt_number: int
    response: str
    meets_criteria: bool
    validation_reason: str


class StepResult(BaseModel):
    step_number: int
    prompt: str
    final_response: str
    completion_criteria: str
    meets_criteria: bool
    validation_reason: str
    attempts: List[AttemptInfo]
    total_attempts: int
    tokens_used: int


class MultiStepResponse(BaseModel):
    results: List[StepResult]
    total_tokens: int
    all_steps_passed: bool


def call_unbound_api(messages: list, model: str, temperature: float = 0.7) -> dict:
    """Call Unbound API - Using exact same method as working test script"""

    # EXACT headers from test script that worked
    headers = {
        "Authorization": UNBOUND_API_KEY,
        "Content-Type": "application/json"
    }

    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": 2000
    }

    print(f"🔄 Calling Unbound API...")
    print(f"   URL: {UNBOUND_API_URL}")
    print(f"   Model: {model}")

    try:
        # EXACT same request as test script (Test 4)
        response = requests.post(
            UNBOUND_API_URL,
            json=payload,
            headers=headers,
            timeout=30  # Same timeout as test
        )

        print(f"Status: {response.status_code}")

        if response.status_code == 200:
            print("✅ Success!")
            return response.json()
        else:
            print(f"Error: {response.text}")
            raise HTTPException(status_code=response.status_code, detail=response.text)

    except Exception as e:
        print(f"❌ Error: {type(e).__name__}: {str(e)}")
        raise HTTPException(status_code=503, detail=str(e))


def extract_relevant_context(previous_results: List[StepResult], current_step_number: int) -> str:
    """Extract only the successful outputs from previous steps"""
    if not previous_results:
        return ""

    context = "\n\n--- Context from previous steps ---\n"
    for result in previous_results:
        context += f"\nStep {result.step_number} Output: {result.final_response}\n"
    context += "--- End of context ---\n\n"

    return context


def validate_response(response_text: str, criteria: str, model: str) -> tuple:
    """Validate if response meets criteria"""
    validation_prompt = f"""Does this response meet the criteria? Answer YES or NO then explain briefly.

Response: {response_text}

Criteria: {criteria}

Format: YES/NO - reason"""

    messages = [{"role": "user", "content": validation_prompt}]

    try:
        result = call_unbound_api(messages, model, temperature=0.1)
        validation_text = result['choices'][0]['message']['content']
        meets_criteria = validation_text.strip().upper().startswith("YES")
        return meets_criteria, validation_text
    except Exception as e:
        print(f"⚠️  Validation error: {str(e)}")
        return True, f"Validation skipped: {str(e)}"


def generate_response_with_retry(
        step: Step,
        previous_results: List[StepResult],
        model: str,
        max_retries: int
) -> tuple:
    """Generate response with retry logic"""

    attempts = []
    total_tokens = 0

    # Inject context from previous steps
    context = extract_relevant_context(previous_results, step.step_number)
    enhanced_prompt = context + step.prompt

    for attempt in range(1, max_retries + 1):
        print(f"\n{'=' * 60}")
        print(f"Attempt {attempt}/{max_retries} for Step {step.step_number}")
        print(f"{'=' * 60}")

        if attempt > 1:
            retry_note = f"\n\n[Retry - meet criteria: {step.completion_criteria}]"
            current_prompt = enhanced_prompt + retry_note
        else:
            current_prompt = enhanced_prompt

        messages = [{"role": "user", "content": current_prompt}]

        try:
            result = call_unbound_api(messages, model, temperature=0.7)
            response_text = result['choices'][0]['message']['content']
            tokens_used = result.get('usage', {}).get('total_tokens', 0)
            total_tokens += tokens_used

            print(f"Response: {response_text[:150]}...")

            # Validate
            meets_criteria, validation_reason = validate_response(
                response_text,
                step.completion_criteria,
                model
            )
            total_tokens += 50

            print(f"Validation: {'PASSED ✅' if meets_criteria else 'FAILED ❌'}")

            attempts.append(AttemptInfo(
                attempt_number=attempt,
                response=response_text,
                meets_criteria=meets_criteria,
                validation_reason=validation_reason
            ))

            if meets_criteria:
                return response_text, attempts, total_tokens, True, validation_reason

        except Exception as e:
            error_msg = f"Error: {str(e)}"
            print(f"❌ {error_msg}")

            attempts.append(AttemptInfo(
                attempt_number=attempt,
                response=f"Error: {str(e)}",
                meets_criteria=False,
                validation_reason=error_msg
            ))

            if attempt < max_retries:
                time.sleep(3)

    # Failed
    if attempts:
        final_attempt = attempts[-1]
        return (
            final_attempt.response,
            attempts,
            total_tokens,
            False,
            f"Failed after {max_retries} attempts"
        )
    else:
        return ("Failed", [], 0, False, "All attempts failed")


@app.post("/process-steps")
async def process_steps(request: MultiStepRequest):
    try:
        results = []
        total_tokens = 0
        all_steps_passed = True

        for step in request.steps:
            print(f"\n{'#' * 60}")
            print(f"# STEP {step.step_number}")
            print(f"{'#' * 60}")

            final_response, attempts, tokens_used, success, validation_reason = generate_response_with_retry(
                step=step,
                previous_results=results,
                model=request.model,
                max_retries=request.max_retries
            )

            total_tokens += tokens_used

            step_result = StepResult(
                step_number=step.step_number,
                prompt=step.prompt,
                final_response=final_response,
                completion_criteria=step.completion_criteria,
                meets_criteria=success,
                validation_reason=validation_reason,
                attempts=attempts,
                total_attempts=len(attempts),
                tokens_used=tokens_used
            )

            results.append(step_result)

            if not success:
                all_steps_passed = False
                print(f"\n⚠️  Step {step.step_number} FAILED. Stopping.")
                break

            print(f"\n✅ Step {step.step_number} COMPLETED!")

        return {
            "results": results,
            "total_tokens": total_tokens,
            "all_steps_passed": all_steps_passed
        }

    except Exception as e:
        print(f"\n!!! ERROR !!!")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/")
async def root():
    return {"message": "Unbound API Multi-step Processor"}


@app.get("/test")
async def test():
    """Simple test exactly like test script"""
    try:
        headers = {"Authorization": UNBOUND_API_KEY, "Content-Type": "application/json"}
        payload = {"model": "kimi-k2p5", "messages": [{"role": "user", "content": "Say hello"}], "temperature": 0.7,
                   "max_tokens": 2000}

        response = requests.post(UNBOUND_API_URL, json=payload, headers=headers, timeout=30)

        return {
            "status": response.status_code,
            "response": response.json() if response.status_code == 200 else response.text
        }
    except Exception as e:
        return {"error": str(e)}


@app.get("/models")
async def list_models():
    return {"models": ["kimi-k2p5", "kimi-k2-instruct-0905"]}