# RecallRadar

RecallRadar searches openFDA food enforcement records by a keyword in the product description and stores a summary of the newest matching result.

The source covers reported US records. It is not a worldwide recall database, and it does not determine whether a specific product package is affected.

## How it works

1. The caller provides a short search term.
2. The contract queries openFDA for matching food enforcement records, sorted by report date.
3. Independent evaluations compare the search term, result count, and returned recall fields.
4. The contract stores the result, source URL, and response SHA-256 on-chain.

## Possible results

- `FOUND`: A matching recall record was returned.
- `NO_MATCH`: The API explicitly returned no matching record.
- `SOURCE_UNAVAILABLE`: The API could not be reached.
- `UNCLEAR`: The response could not be reliably interpreted.

A `NO_MATCH` result does not prove that a product is recall-free. The search only examines the text in the source record and may miss alternate names, brands, or descriptions.

## Contract interface

### `record_search(search_term)`

Searches product descriptions and stores a summary. The function returns the record ID.

Example input:

    search_term: peanut

### `get_record(record_id)`

Returns the stored record as a JSON string.

### `get_record_count()`

Returns the number of stored records.

## Data source

openFDA Food Enforcement API:

`https://api.fda.gov/food/enforcement.json`

The contract searches `product_description`, requests one result, and sorts by `report_date` descending. openFDA notes that its data may be unvalidated and subject to access limits.

## Deployment and live check

- Contract address: [`0xe24BdEb3c9860ACf4CD3cf0B132a786Fc22Cb562`](https://explorer-studio.genlayer.com/address/0xe24BdEb3c9860ACf4CD3cf0B132a786Fc22Cb562)
- Deployment transaction: [`0x4a38daf0da77607cd1afce5870ab07895a4c0f4dad565feb7b45af60e3e0eb0b`](https://explorer-studio.genlayer.com/tx/0x4a38daf0da77607cd1afce5870ab07895a4c0f4dad565feb7b45af60e3e0eb0b)
- Live search transaction: [`0x46bfda00b252dd94be27d545ac02121e26d4aa8f886d20deb5154cad73c71518`](https://explorer-studio.genlayer.com/tx/0x46bfda00b252dd94be27d545ac02121e26d4aa8f886d20deb5154cad73c71518)

The live search for `peanut` returned 764 matching records. The API's newest returned record was `H-0018-2027`, listed as `Ongoing`, with classification `Class III`. Record ID `0` stores the response. The response SHA-256 is `25f0768f31abec085c50df2891eb04c1c820ca4b8debe8abf19c815a00d31284`.

## Run local tests

    python -m pip install -r requirements-dev.txt
    python -m pytest -q

## Disclaimer

RecallRadar is an informational software demonstration. openFDA records may be incomplete or unvalidated. Verify current official recall notices and product packaging. This project is not medical, legal, or food-safety advice.
