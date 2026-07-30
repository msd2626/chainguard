package com.chainguard.repository;

import com.chainguard.model.WalletRiskCheck;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;

public interface WalletRiskCheckRepository extends JpaRepository<WalletRiskCheck, Long> {
    List<WalletRiskCheck> findByRiskLevel(WalletRiskCheck.RiskLevel riskLevel);
}
