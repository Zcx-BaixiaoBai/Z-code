import os
fn = 'BUTTON_AUDIT_REPORT_v10.html'
print('size:', os.path.getsize(fn), 'bytes')
content = open(fn, encoding='utf-8').read()
print('cards:', content.count("<div class='card'"))
print('shot-grids:', content.count('shot-grid'))
print('shot-cells:', content.count('shot-cell'))
print('base64 images:', content.count('data:image/png;base64'))
print('comments:', content.count('card-commentary'))
print('dark theme cells:', content.count('theme-dark'))
print('light theme cells:', content.count('theme-light'))
print('total chars:', len(content))
