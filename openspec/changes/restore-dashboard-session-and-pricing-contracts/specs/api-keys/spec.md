## ADDED Requirements

### Requirement: Inherited long-context tier prices

Above a model's long-context threshold, Priority, Fast and Ultrafast SHALL use explicit tier long-context rates where available and otherwise inherit the model's long-context adjustment for each token category.

#### Scenario: Tier has ordinary prices and a model-wide adjustment
- **WHEN** input exceeds the threshold and the tier has no long-context prices
- **THEN** uncached input, cached input and output use the tier prices adjusted by their respective model long-context ratios

### Requirement: Explicit removal of empty account restrictions

The key editor SHALL preserve an existing empty account restriction until the operator selects accounts or explicitly removes the restriction.

#### Scenario: Edit key name
- **WHEN** the operator renames a key with an empty account restriction
- **THEN** the submitted update omits account assignments
