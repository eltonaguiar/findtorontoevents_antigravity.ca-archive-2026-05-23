with open('alpha_engine/regime_orchestrator.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Show lines around 545-555 to see the issue
for i, line in enumerate(lines[543:558], start=544):
    print(f'{i}: {repr(line)}')