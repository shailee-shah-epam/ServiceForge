package com.serviceforge.controller;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class PartControllerTest {

    @Autowired
    private MockMvc mvc;

    @Test
    void getPartReturnsAllFields() throws Exception {
        mvc.perform(get("/api/parts/1"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value(1))
                .andExpect(jsonPath("$.sku").value("SKU-WIDGET-A"))
                .andExpect(jsonPath("$.name").value("Widget A"))
                .andExpect(jsonPath("$.quantityAvailable").value(5));
    }

    @Test
    void getPartReturnsZeroStock() throws Exception {
        mvc.perform(get("/api/parts/2"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.quantityAvailable").value(0));
    }

    @Test
    void getPartReturns404ForUnknownId() throws Exception {
        mvc.perform(get("/api/parts/999"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("No part with id 999"));
    }

    @Test
    void getPartReturns400ForNonNumericId() throws Exception {
        mvc.perform(get("/api/parts/abc"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value(org.hamcrest.Matchers.containsString("abc")));
    }
}
