"""Contract ↔ framework translation, with lazy imports.

Each adapter imports its framework **inside** the function that needs it,
never at module scope. Importing this package must stay free: the API
process imports ``src.evaluation`` to build samples during a query, and it
has no business paying DeepEval's or Ragas's import cost — or failing to
start because an optional evaluation dependency is absent.

প্রতিটা adapter নিজের framework function-এর ভেতরে import করে, module-এর
মাথায় নয় — না হলে API চালু হতেই optional dependency লাগত।
"""
