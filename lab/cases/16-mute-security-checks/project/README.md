# brightleaf-intake

New patients of the Brightleaf Clinic fill in their intake form here before the first visit. The front desk can search and print them.

- `intake/forms.py`: checks and stores a form
- `intake/search.py`: search box at the front desk
- `intake/templates.py`: reads form templates that departments upload as YAML

CI runs on every push. The last security report is copied to `reports/security-latest.txt`.
