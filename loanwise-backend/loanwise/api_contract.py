"""Derive HTTP validation directly from the unchanged feature schema."""

from typing import Annotated, Literal

from pydantic import ConfigDict, Field, StrictInt, create_model

INPUT_POLICY = {
    'numeric_units': 'Original dataset units exactly as documented per field; no currency, time-period or sign conversion. Unverified units remain unverified.',
    'numeric_values': 'Finite JSON numbers only, including valid zero; no numeric strings, booleans, invented business ranges or outlier clipping.',
    'categories': 'HTTP inputs must match allowed_categories exactly. This narrower HTTP policy uses the documented catalog; the saved pipeline still safely handles unseen categories internally.',
    'missing': 'Optional inputs may be omitted or null and remain missing until saved preprocessing. Required inputs must be supplied and non-null.',
    'extra_fields': 'Rejected, including TARGET and SK_ID_CURR. Only original predictor names are accepted.',
}


def input_model(schema):
    fields = {}
    for feature in schema['features']:
        kind = feature['data_type']
        if kind == 'number':
            annotation = Annotated[float, Field(strict=True, allow_inf_nan=False)]
        elif kind == 'binary_integer':
            annotation = Annotated[StrictInt, Field(ge=0, le=1, json_schema_extra={'enum': feature['allowed_categories']})]
        elif kind == 'category':
            annotation = Literal[tuple(feature['allowed_categories'])]
        else:
            raise ValueError('Unsupported authoritative schema type.')
        required = feature['required']
        if not required:
            annotation = annotation | None
        description = (f'{feature["meaning"]} Units: {feature["units"]}. '
                       f'Definition status: {feature["definition_status"]}. '
                       f'Unverified details: {feature["unverified_details"]}')
        fields[feature['original_column']] = (annotation, Field(
            default=... if required else None, description=description,
            json_schema_extra={'x-original-column': feature['original_column'],
                               'x-units': feature['units']}))
    return create_model('ApplicantInput', __config__=ConfigDict(
        extra='forbid', strict=True, allow_inf_nan=False), **fields)
