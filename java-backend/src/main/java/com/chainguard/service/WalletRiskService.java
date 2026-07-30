package com.chainguard.service;

import com.chainguard.dto.WalletRiskResponse;
import com.chainguard.model.WalletRiskCheck;
import com.chainguard.repository.WalletRiskCheckRepository;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.Map;
import java.util.concurrent.ExecutionException;

@Service
public class WalletRiskService {

    private final MlClient mlClient;
    private final WalletRiskCheckRepository repository;

    public WalletRiskService(MlClient mlClient, WalletRiskCheckRepository repository) {
        this.mlClient = mlClient;
        this.repository = repository;
    }

    @SuppressWarnings("unchecked")
    public WalletRiskResponse checkWallet(String walletId, String requestedBy) {
        Map<String, Object> result;
        try {
            result = mlClient.walletRiskAsync(walletId).get();
        } catch (InterruptedException | ExecutionException e) {
            Thread.currentThread().interrupt();
            result = Map.of(
                    "wallet_id", walletId, "risk_probability", -1.0,
                    "risk_level", "UNKNOWN_NEEDS_MANUAL_REVIEW",
                    "model_used", "NONE_ERROR", "signals", Map.of()
            );
        }

        double probability = ((Number) result.getOrDefault("risk_probability", -1.0)).doubleValue();
        String riskLevelStr = String.valueOf(result.getOrDefault("risk_level", "UNKNOWN"));
        String modelUsed = String.valueOf(result.getOrDefault("model_used", "UNKNOWN"));

        WalletRiskCheck check = new WalletRiskCheck();
        check.setWalletId(walletId);
        check.setRiskProbability(probability);
        try {
            check.setRiskLevel(WalletRiskCheck.RiskLevel.valueOf(riskLevelStr));
        } catch (IllegalArgumentException ignored) {
            check.setRiskLevel(null); // e.g. UNKNOWN_NEEDS_MANUAL_REVIEW doesn't map to the enum — level is still shown in the response
        }
        check.setModelUsed(modelUsed);
        check.setRequestedBy(requestedBy);
        check.setCheckedAt(Instant.now());
        repository.save(check);

        return new WalletRiskResponse(
                walletId, probability, riskLevelStr, modelUsed, result.get("signals")
        );
    }
}
