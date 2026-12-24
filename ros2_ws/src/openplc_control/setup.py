from setuptools import setup

package_name = "openplc_control"

setup(
    name=package_name,
    version="0.1.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="Muhammad Achad Ansori",
    maintainer_email="94736530+achadansori@users.noreply.github.com",
    description="PLC program, camera inspection and operator panel of the OK / NG sorter.",
    license="MIT",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "plc_node = openplc_control.plc_node:main",
            "vision_node = openplc_control.vision_node:main",
            "panel_node = openplc_control.panel_node:main",
        ],
    },
)
