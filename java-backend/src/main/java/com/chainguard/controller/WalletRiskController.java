package com.chainguard.controller;

import com.chainguard.dto.WalletRiskResponse;
import com.chainguard.model.WalletRiskCheck;
import com.chainguard.repository.WalletRiskCheckRepository;
import com.chainguard.service.WalletRiskService;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/v1/wallets")
public class WalletRiskController {

    private final WalletRiskService walletRiskService;
    private final WalletRiskCheckRepository repository;

    public WalletRiskController(WalletRiskService walletRiskService, WalletRiskCheckRepository repository) {
        this.walletRiskService = walletRiskService;
        this.repository = repository;
    }

    public record WalletRiskRequest(@NotBlank String walletId) {}

    @PostMapping("/risk-check")
    public ResponseEntity<WalletRiskResponse> checkWallet(@RequestBody WalletRiskRequest request,
                                                            Authentication authentication) {
        String caller = authentication != null ? authentication.getName() : "unknown";
        return ResponseEntity.ok(walletRiskService.checkWallet(request.walletId(), caller));
    }

    @GetMapping("/risk/{riskLevel}")
    public ResponseEntity<List<WalletRiskCheck>> byRiskLevel(@PathVariable WalletRiskCheck.RiskLevel riskLevel) {
        return ResponseEntity.ok(repository.findByRiskLevel(riskLevel));
    }

    @GetMapping("/history")
    public ResponseEntity<List<WalletRiskCheck>> history() {
        return ResponseEntity.ok(repository.findAll());
    }
}
