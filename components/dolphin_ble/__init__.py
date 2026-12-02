import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import esp32_ble_tracker
from esphome.components import time as time_
from esphome.const import CONF_ID, CONF_MAC_ADDRESS
from esphome import pins

CODEOWNERS = ["@local"]
DEPENDENCIES = ["esp32_ble_tracker"]

CONF_TIME_ID = "time_id"
CONF_TIME_IDS = "time_ids"
CONF_TEMPERATURE_SUPPORTED = "temperature_supported"
CONF_WIRED_BUS_TX_PIN = "wired_bus_tx_pin"
CONF_WIRED_BUS_RX_PIN = "wired_bus_rx_pin"
CONF_WIRED_BUS_CAPTURE_AT_BOOT = "wired_bus_capture_at_boot"
CONF_WIRED_BUS_IDLE_GAP = "wired_bus_idle_gap"

dolphin_ble_ns = cg.esphome_ns.namespace("dolphin_ble")
DolphinBle = dolphin_ble_ns.class_("DolphinBle", cg.Component)

CONFIG_SCHEMA = cv.Schema(
    {
        cv.GenerateID(): cv.declare_id(DolphinBle),
        cv.Optional(CONF_MAC_ADDRESS, default=""): cv.Any(
            cv.mac_address, cv.one_of("", lower=True)
        ),
        cv.Optional(CONF_TIME_ID): cv.use_id(time_.RealTimeClock),
        cv.Optional(CONF_TIME_IDS): cv.ensure_list(cv.use_id(time_.RealTimeClock)),
        cv.Optional(CONF_TEMPERATURE_SUPPORTED, default=False): cv.boolean,
        # The wired-bus monitor is optional. Leave both pins out on boards
        # without a tap on the cable (or without GPIO32/33, such as ESP32-C6).
        cv.Inclusive(CONF_WIRED_BUS_TX_PIN, "wired_bus"):
            pins.internal_gpio_input_pin_schema,
        cv.Inclusive(CONF_WIRED_BUS_RX_PIN, "wired_bus"):
            pins.internal_gpio_input_pin_schema,
        cv.Optional(CONF_WIRED_BUS_CAPTURE_AT_BOOT, default=False): cv.boolean,
        cv.Optional(CONF_WIRED_BUS_IDLE_GAP, default="5ms"):
            cv.positive_time_period_microseconds,
    }
).extend(cv.COMPONENT_SCHEMA).extend(esp32_ble_tracker.ESP_BLE_DEVICE_SCHEMA)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    cg.add(var.set_mac_address(str(config[CONF_MAC_ADDRESS])))
    cg.add(var.set_temperature_supported(config[CONF_TEMPERATURE_SUPPORTED]))
    if CONF_WIRED_BUS_TX_PIN in config:
        tx_pin = await cg.gpio_pin_expression(config[CONF_WIRED_BUS_TX_PIN])
        rx_pin = await cg.gpio_pin_expression(config[CONF_WIRED_BUS_RX_PIN])
        cg.add(var.set_wired_bus_tx_pin(tx_pin))
        cg.add(var.set_wired_bus_rx_pin(rx_pin))
    cg.add(var.set_wired_bus_capture_at_boot(config[CONF_WIRED_BUS_CAPTURE_AT_BOOT]))
    cg.add(var.set_wired_bus_idle_gap_us(config[CONF_WIRED_BUS_IDLE_GAP].total_microseconds))
    await esp32_ble_tracker.register_ble_device(var, config)
    if CONF_TIME_ID in config:
        time_var = await cg.get_variable(config[CONF_TIME_ID])
        cg.add(var.set_time_id(time_var))
    for time_id in config.get(CONF_TIME_IDS, []):
        time_var = await cg.get_variable(time_id)
        cg.add(var.add_time_id(time_var))
