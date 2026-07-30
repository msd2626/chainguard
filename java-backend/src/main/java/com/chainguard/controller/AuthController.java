package com.chainguard.controller;

import com.chainguard.security.JwtUtil;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.ResponseEntity;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

/**
 * Minimal login endpoint for demo/interview purposes — see FraudShield's
 * AuthController for the full rationale. Same pattern reused here.
 */
@RestController
@RequestMapping("/api/v1/auth")
public class AuthController {

    private final JwtUtil jwtUtil;
    private final PasswordEncoder passwordEncoder;

    @Value("${chainguard.security.demo-username:analyst}")
    private String demoUsername;

    // BCrypt hash of "changeit123" — override via DEMO_PASSWORD_HASH env var
    // for anything beyond local testing.
    @Value("${chainguard.security.demo-password-hash:$2b$04$eZOJAxMb2GszjDuicHyTnuxUqrFPLYskHedf5Oq76deeOX11Z0bq2}")
    private String demoPasswordHash;

    public AuthController(JwtUtil jwtUtil, PasswordEncoder passwordEncoder) {
        this.jwtUtil = jwtUtil;
        this.passwordEncoder = passwordEncoder;
    }

    @PostMapping("/login")
    public ResponseEntity<?> login(@RequestBody Map<String, String> body) {
        String username = body.get("username");
        String password = body.get("password");

        if (username == null || password == null
                || !username.equals(demoUsername)
                || !passwordEncoder.matches(password, demoPasswordHash)) {
            return ResponseEntity.status(401).body(Map.of("error", "Invalid credentials"));
        }

        String token = jwtUtil.generateToken(username);
        return ResponseEntity.ok(Map.of("token", token, "expiresInMs", 3600000));
    }
}
