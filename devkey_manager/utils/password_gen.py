"""密码生成器模块"""

import random
import string
from typing import Optional


class PasswordGenerator:
    """随机强密码生成器。"""

    # 字符集
    LOWERCASE = string.ascii_lowercase
    UPPERCASE = string.ascii_uppercase
    DIGITS = string.digits
    SYMBOLS = "!@#$%^&*()-_=+[]{}|;:,.<>?"

    @classmethod
    def generate(
        cls,
        length: int = 16,
        use_uppercase: bool = True,
        use_digits: bool = True,
        use_symbols: bool = True,
        exclude_ambiguous: bool = True,
    ) -> str:
        """
        生成随机密码。

        Args:
            length: 密码长度，默认 16
            use_uppercase: 包含大写字母
            use_digits: 包含数字
            use_symbols: 包含符号
            exclude_ambiguous: 排除易混淆字符 (0/O, 1/l/I)
        """
        if length < 4:
            length = 4

        charset = cls.LOWERCASE
        required_chars = []

        if exclude_ambiguous:
            charset = charset.replace("l", "")
            ambiguous = "0OI1"
        else:
            ambiguous = ""

        if use_uppercase:
            upper = cls.UPPERCASE
            if exclude_ambiguous:
                upper = upper.replace("O", "").replace("I", "")
            charset += upper
            required_chars.append(random.choice(upper))

        if use_digits:
            digits = cls.DIGITS
            if exclude_ambiguous:
                digits = digits.replace("0", "").replace("1", "")
            charset += digits
            required_chars.append(random.choice(digits))

        if use_symbols:
            charset += cls.SYMBOLS
            required_chars.append(random.choice(cls.SYMBOLS))

        # 填充剩余长度
        remaining = length - len(required_chars)
        password_chars = required_chars + [
            random.choice(charset) for _ in range(remaining)
        ]

        # 打乱顺序
        random.shuffle(password_chars)
        return "".join(password_chars)
