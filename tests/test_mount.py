import unittest

from wearreel.mount.service import (exposure_scan, head_calibration, lamp_range, mount_status, photometer,
                                    print_support, reader_slice, station_check, tape)
from wearreel.reel.service import print_reel

from fixtures import data, inserted, reel, shelf


class TestMount(unittest.TestCase):
    def test_wrong_cassette_fingerprint_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'different edition'):
            inserted(reel(),reel_digest='0'*64)

    def test_reverse_uses_physical_lead_blank_limit(self):
        request=data('manual')
        request['stock']={'leader':1,'trailer':3,'capacity':16}
        record=print_reel(shelf(),request)
        mounted=inserted(record,orientation=-1,trim_front=3,trim_back=1)
        self.assertEqual(tape(record,mounted)[:3],[66,65,56])
        with self.assertRaisesRegex(ValueError,'front'):
            inserted(record,orientation=1,trim_front=3)

    def test_trimmed_tape_exposes_actual_sensor_coordinates(self):
        record=reel()
        mounted=inserted(record,orientation=-1,trim_front=1)
        report=reader_slice(record,mounted,{'start':9,'end':11})
        self.assertEqual(report['values'],[26,25])
        self.assertEqual(report['physical'],[9,11])
        self.assertEqual(mount_status(record,mounted)['leading_blank'],1)
        self.assertEqual(print_support(record,mounted)['image_bands'],[[1,13]])

    def test_same_mount_cannot_read_a_different_reel(self):
        record=reel()
        mounted=inserted(record)
        altered={**record,'digest':'f'*64}
        with self.assertRaisesRegex(ValueError,'match'):
            tape(altered,mounted)

    def test_station_check_preserves_physical_observation_order(self):
        record=reel()
        mounted=inserted(record,orientation=-1,trim_front=1)
        report=station_check(record,mounted,{'observations':[{'position':2,'gray':1},{'position':0,'gray':0}]})
        self.assertEqual(report['sampled'],2)
        self.assertEqual(report['differences'],[{'position':2,'station_gray':1,'loaded_gray':65}])

    def test_blank_runs_and_last_partial_bin(self):
        record=reel()
        mounted=inserted(record)
        self.assertEqual(exposure_scan(record,mounted)['runs'][0]['physical'],[0,2])
        bins=photometer(record,mounted,{'start':0,'end':5,'width':2})['bins']
        self.assertIsNone(bins[0]['gray_mean'])
        self.assertEqual(bins[-1]['physical'],[4,5])
        self.assertEqual(bins[-1]['gray_mean'],[25,1])
        self.assertEqual(lamp_range(record,mounted)['first_lightest'],13)

    def test_station_can_measure_lead_and_exposure_separately(self):
        record=reel()
        mounted=inserted(record,trim_front=2)
        report=head_calibration(record,mounted,{'minimum_blank':1,'required_exposures':12})
        self.assertFalse(report['blank_target_met'])
        self.assertTrue(report['exposure_target_met'])
