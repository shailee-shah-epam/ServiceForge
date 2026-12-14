package com.serviceforge.controller;

import java.util.List;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.serviceforge.dto.PartResponse;
import com.serviceforge.dto.PartStockResponse;
import com.serviceforge.service.PartService;

@RestController
@RequestMapping("/api/parts")
public class PartsController {

    private final PartService partService;

    public PartsController(PartService partService) {
        this.partService = partService;
    }

    @GetMapping
    public ResponseEntity<List<PartResponse>> getParts(@RequestParam(name = "search", required = false) String search) {
        return ResponseEntity.ok(partService.getParts(search));
    }

    @GetMapping("/{partId}/stock")
    public ResponseEntity<PartStockResponse> getPartStock(@PathVariable("partId") Long partId) {
        return ResponseEntity.ok(partService.getPartStock(partId));
    }
}
