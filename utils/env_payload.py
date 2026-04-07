"""
共享的环境(Profile) payload 常量 - 创建环境时的基础参数模板
"""

from core import config


ENV_BASE = {
    "browser": "CHROME",
    "os": {"windows": ["windows-all"], "mac": [], "android": [], "ios": [], "linux": []},
    "ua_type": "[\"all\"]",
    "ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.6166.0 Safari/537.36",
    "ua_os": "WINDOWS",
    "proxy_way": "CUSTOM",
    "proxy_type": "NON_USE",
    "proxy_ip_type": "IPAPI",
    "config": "{\"acceptLangType\":\"ip\",\"acceptLangValue\":[\"en-US\",\"en\"],\"langType\":\"acceptLang\",\"langValue\":\"local\",\"timezoneType\":\"ip\",\"timezoneValue\":\"local\",\"geoType\":\"ask\",\"geoSubType\":\"ip\",\"geoValue\":{},\"fontType\":\"custom\",\"fontValue\":[\"Academy Engraved LET\",\"Yu Gothic UI\"],\"webrtcType\":\"disable\",\"webrtcValue\":\"\",\"canvasType\":\"noise\",\"canvasValue\":\"42541\",\"ratioType\":\"truth\",\"ratioValue\":\"\",\"webGLImageType\":\"noise\",\"webGLImageValue\":\"92132\",\"webGLMetadataType\":\"custom\",\"webglManufacturer\":\"Google Inc. (AMD)\",\"webglRender\":\"ANGLE (AMD, Radeon RX 580 Series Direct3D11 vs_5_0 ps_5_0, D3D11-31.0.14051.5006)\",\"webGPUType\":\"disable\",\"audioContextType\":\"noise\",\"audioContextValue\":91094,\"clientRectsType\":\"noise\",\"clientRectsValue\":3530,\"deviceMemoryValue\":\"8\",\"trackType\":\"0\",\"batteryType\":\"noise\",\"batteryValue\":62582,\"portType\":\"1\",\"portValue\":\"\",\"accelerateType\":\"0\",\"hardwareConcurrencyValue\":\"12\",\"ratioWidth\":\"\"}",
    "data_config": "{\"type\":0,\"dataType\":\"global\"}",
    "browser_config": "{\"type\":0,\"browserType\":\"global\"}",
    "env_mutil_open_type": "GLOBAL",
}


def default_create_kernel_version() -> str:
    value = config.get("env_defaults", "create_kernel_version", default="134")
    return str(value).strip() if value is not None else ""


def build_env_payload(group_id: str | None = None, name: str | None = None, **kwargs) -> dict:
    payload = {**ENV_BASE}
    if "kernel_version" not in kwargs and "browser_version_id" not in kwargs:
        default_kernel = default_create_kernel_version()
        if default_kernel:
            payload["kernel_version"] = default_kernel
    if group_id is not None:
        payload["group_id"] = group_id
    if name is not None:
        payload["name"] = name
    payload.update(kwargs)
    return payload
