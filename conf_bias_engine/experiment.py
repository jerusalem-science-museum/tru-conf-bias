from conf_bias_engine.utils.logging import LOGGER


class ConfBiasExperiment:
    def __init__(self, arduino):
        self.arduino = arduino
        self.logger = LOGGER
