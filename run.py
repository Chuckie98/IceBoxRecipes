"""开发服务器入口：python run.py（默认 http://127.0.0.1:5000）。

环境变量：
  PORT          监听端口，默认 5000
  ICEBOX_DEBUG  设为 0 关闭调试模式和自动重载
"""

import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("ICEBOX_DEBUG", "1") != "0",
    )
