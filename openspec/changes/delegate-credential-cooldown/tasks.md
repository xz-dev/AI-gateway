## 1. Routing policy

- [x] 1.1 Update validation, templates, operator docs and private candidate; compare parsed resources and run policy self-tests.
- [x] 1.2 Replay consecutive requests with the pinned AISIX image and mock CPA to prove bounded fallback and no prior-request suppression.

## 2. First output

- [x] 2.1 Set native Sub2API first-output values and verify the guarded preview changes only those two environment variables.
- [x] 2.2 Verify the release procedure and rollback instructions describe the affected fields, credentials and separate approval gates. Run strict OpenSpec validation.

## 3. Deployment

- [x] 3.1 After management authorization is restored, preview the expanded route diff and obtain interruption approval. Verify effective AISIX models, credential references and route policy after activation.
- [x] 3.2 After Sub2API plan and window approval, verify the running environment, unchanged image, health and neighboring containers. Record the results and rollback reference.
