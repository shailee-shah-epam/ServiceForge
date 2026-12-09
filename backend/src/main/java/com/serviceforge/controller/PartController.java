package com.serviceforge.controller;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.dto.ApiError;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/parts")
public class PartController {

    private final MockDataStore dataStore;

    public PartController(MockDataStore dataStore) {
        this.dataStore = dataStore;
    }

    @GetMapping("/{partId}")
    public ResponseEntity<?> getPart(@PathVariable Long partId) {
        return dataStore.findPart(partId)
                .map(part -> ResponseEntity.ok().body((Object) part))
                .orElseGet(() -> ResponseEntity.status(404).body(new ApiError("No part with id " + partId)));
    }
}
