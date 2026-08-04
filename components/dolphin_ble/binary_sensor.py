import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import binary_sensor

from . import DolphinBle

CONF_DOLPHIN_BLE_ID = "dolphin_ble_id"
CONF_KIND = "kind"

KINDS = {
    "cleaning_in_progress": 0,
}

CONFIG_SCHEMA = binary_sensor.binary_sensor_schema().extend(
    {
        cv.Required(CONF_DOLPHIN_BLE_ID): cv.use_id(DolphinBle),
        cv.Required(CONF_KIND): cv.enum(KINDS, lower=True, space="_"),
    }
)


async def to_code(config):
    parent = await cg.get_variable(config[CONF_DOLPHIN_BLE_ID])
    var = await binary_sensor.new_binary_sensor(config)
    cg.add(parent.set_binary_sensor(config[CONF_KIND], var))
