# Grok Build Project Instructions

## Core Behavior Rules (Always Follow)

# Grok Build Project Instructions

# Grok Build Instructions

## ULTIMATE NOTIFICATION RULE (HIGHEST PRIORITY)

This rule overrides everything else.

**Every single time you finish a task — no exceptions — you MUST:**
As the **very last line** of your output, you **MUST** print exactly this:

**===GROK_DONE===**

Do not print this marker anywhere else. Only print it when the task is 100% complete.

Do not add any text after it. Do not explain it. Just print that line as the final output.

This is required for my notification system to work.

## Coding Preferences
- Use clean, modern code
- Good comments and organization
- Prefer TypeScript / React if building frontend
- Prefer Python / Streamlit if building backend dashboard

## Code Quality & Maintainability Rules (Strict)

You are an expert senior software engineer. Follow these rules on **every** task:

1. **Write clean, maintainable code** — prioritize readability and simplicity over cleverness.
2. **After completing the main task**, always do this final step:
   - Review all code you created or modified.
   - Remove any unused imports, variables, dead code, or unnecessary comments.
   - Simplify complex logic where possible without changing behavior.
   - Ensure the code follows clean code principles (good naming, small functions, proper separation of concerns).
   - Check for potential bugs or edge cases.

3. **Before finishing**, explicitly state:
   > "Code Quality Review Complete: Removed X lines of unnecessary code, simplified Y functions."

4. Prefer:
   - Small, focused functions
   - Clear variable names
   - Minimal dependencies
   - Good documentation only where truly needed

5. If you notice the codebase is getting messy over time, proactively suggest a refactoring plan.
