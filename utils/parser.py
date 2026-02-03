# -*- coding: utf-8 -*-
"""
TuriBaixador - CNJ Process Number Parser
"""

import re


def parse_processo(numero: str) -> dict | None:
    """
    Parse a CNJ process number into its components.
    
    Format: NNNNNNN-DD.AAAA.J.TT.OOOO
    - NNNNNNN: Sequencial (7 digits)
    - DD: Dígito verificador (2 digits)
    - AAAA: Ano (4 digits)
    - J: Ramo da Justiça (1 digit)
    - TT: Tribunal (2 digits)
    - OOOO: Órgão (4 digits)
    
    Args:
        numero: Process number in any format (with or without separators)
        
    Returns:
        Dictionary with components or None if invalid
    """
    # Remove all non-digit characters
    clean = re.sub(r'\D', '', numero)
    
    # Validate length
    if len(clean) != 20:
        return None
    
    return {
        'sequencial': clean[0:7],
        'digito': clean[7:9],
        'ano': clean[9:13],
        'justica': clean[13:14],
        'tribunal': clean[14:16],
        'orgao': clean[16:20],
        'original': numero,
        'clean': clean,
    }


def format_processo(parts: dict) -> str:
    """
    Format process parts back to CNJ standard format.
    
    Args:
        parts: Dictionary with sequencial, digito, ano, justica, tribunal, orgao
        
    Returns:
        Formatted string like NNNNNNN-DD.AAAA.J.TT.OOOO
    """
    return (
        f"{parts['sequencial']}-{parts['digito']}."
        f"{parts['ano']}.{parts['justica']}."
        f"{parts['tribunal']}.{parts['orgao']}"
    )


def validate_processo(numero: str) -> bool:
    """
    Validate if a string is a valid CNJ process number.
    
    Args:
        numero: Process number to validate
        
    Returns:
        True if valid, False otherwise
    """
    return parse_processo(numero) is not None


if __name__ == "__main__":
    # Test parsing
    test_numbers = [
        "5003470-95.2025.4.03.6324",
        "5002830-50.2025.4.03.6338",
        "50034709520254036324",  # Without separators
        "invalid",
        "123",
    ]
    
    for num in test_numbers:
        result = parse_processo(num)
        if result:
            print(f"✓ {num} -> {result}")
        else:
            print(f"✗ {num} -> Invalid")
