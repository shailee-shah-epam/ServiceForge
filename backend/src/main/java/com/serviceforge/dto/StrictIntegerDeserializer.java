package com.serviceforge.dto;

import java.io.IOException;

import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.deser.std.StdDeserializer;

/**
 * Accepts only JSON integer tokens that fit a long; fractions, strings, booleans and larger values
 * are rejected instead of being coerced into a different allocation.
 */
public class StrictIntegerDeserializer extends StdDeserializer<Long> {

    private static final long serialVersionUID = 1L;

    public StrictIntegerDeserializer() {
        super(Long.class);
    }

    @Override
    public Long deserialize(JsonParser parser, DeserializationContext context) throws IOException {
        if (parser.currentToken() == JsonToken.VALUE_NUMBER_INT) {
            JsonParser.NumberType type = parser.getNumberType();
            if (type == JsonParser.NumberType.INT || type == JsonParser.NumberType.LONG) {
                return parser.getLongValue();
            }
        }
        return (Long) context.handleUnexpectedToken(Long.class, parser);
    }
}
