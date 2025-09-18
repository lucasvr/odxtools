#! /usr/bin/python3
#
# SPDX-License-Identifier: MIT
import pathlib
from enum import IntEnum
from io import BytesIO
from itertools import chain
from typing import Any
from xml.etree import ElementTree

from packaging.version import Version

import odxtools.uds as uds
from odxtools.additionalaudience import AdditionalAudience
from odxtools.audience import Audience
from odxtools.companydata import CompanyData
from odxtools.companydocinfo import CompanyDocInfo
from odxtools.companyspecificinfo import CompanySpecificInfo
from odxtools.comparaminstance import ComparamInstance
from odxtools.comparamspec import ComparamSpec
from odxtools.comparamsubset import ComparamSubset
from odxtools.compumethods.compucategory import CompuCategory
from odxtools.compumethods.compuconst import CompuConst
from odxtools.compumethods.compuinternaltophys import CompuInternalToPhys
from odxtools.compumethods.compumethod import CompuMethod
from odxtools.compumethods.compuscale import CompuScale
from odxtools.compumethods.identicalcompumethod import IdenticalCompuMethod
from odxtools.compumethods.limit import Limit
from odxtools.compumethods.texttablecompumethod import TexttableCompuMethod
from odxtools.database import Database
from odxtools.dataobjectproperty import DataObjectProperty
from odxtools.description import Description
from odxtools.diagdatadictionaryspec import DiagDataDictionarySpec
from odxtools.diaglayercontainer import DiagLayerContainer
from odxtools.diaglayers.basevariant import BaseVariant
from odxtools.diaglayers.basevariantraw import BaseVariantRaw
from odxtools.diaglayers.diaglayertype import DiagLayerType
from odxtools.diaglayers.ecuvariant import EcuVariant
from odxtools.diaglayers.ecuvariantraw import EcuVariantRaw
from odxtools.diaglayers.protocol import Protocol
from odxtools.diaglayers.protocolraw import ProtocolRaw
from odxtools.diagservice import DiagService
from odxtools.docrevision import DocRevision
from odxtools.exceptions import odxrequire
from odxtools.functionalclass import FunctionalClass
from odxtools.modification import Modification
from odxtools.nameditemlist import NamedItemList
from odxtools.odxdoccontext import OdxDocContext
from odxtools.odxlink import DocType, OdxDocFragment, OdxLinkId, OdxLinkRef
from odxtools.odxtypes import DataType
from odxtools.parameters.codedconstparameter import CodedConstParameter
from odxtools.parameters.matchingrequestparameter import MatchingRequestParameter
from odxtools.parameters.nrcconstparameter import NrcConstParameter
from odxtools.parameters.tablekeyparameter import TableKeyParameter
from odxtools.parameters.tablestructparameter import TableStructParameter
from odxtools.parameters.valueparameter import ValueParameter
from odxtools.parentref import ParentRef
from odxtools.physicaldimension import PhysicalDimension
from odxtools.physicaltype import PhysicalType
from odxtools.preconditionstateref import PreConditionStateRef
from odxtools.progcode import ProgCode
from odxtools.relateddoc import RelatedDoc
from odxtools.request import Request
from odxtools.response import Response, ResponseType
from odxtools.singleecujob import SingleEcuJob
from odxtools.standardlengthtype import StandardLengthType
from odxtools.state import State
from odxtools.statechart import StateChart
from odxtools.statetransition import StateTransition
from odxtools.statetransitionref import StateTransitionRef
from odxtools.structure import Structure
from odxtools.table import Table
from odxtools.tablerow import TableRow
from odxtools.teammember import TeamMember
from odxtools.unit import Unit
from odxtools.unitgroup import UnitGroup
from odxtools.unitgroupcategory import UnitGroupCategory
from odxtools.unitspec import UnitSpec
from odxtools.xdoc import XDoc

ODX_VERSION = Version("2.2.0")


class SensorSID(IntEnum):
    """The DummySensor specific service IDs.

    These are ECU specific service IDs allocated by the UDS standard.
    """

    #ForwardFlip = 0xBA
    #Headstand = 0xBC
    #ForwardFlipCondition = 0xBD


# extend the Sensor SIDs by the UDS ones
tmp = [(i.name, i.value) for i in chain(uds.SID, SensorSID)]
SID: Any = IntEnum("SID", tmp)  # type: ignore[misc]

dlc_short_name = "DummySensor"

# document fragment for everything except the communication parameters
doc_frags = (OdxDocFragment(dlc_short_name, DocType.CONTAINER),)

# document fragments for communication parameters
cp_dwcan_doc_frags = (OdxDocFragment("ISO_11898_2_DWCAN", DocType.COMPARAM_SUBSET),)
cp_iso15765_2_doc_frags = (OdxDocFragment("ISO_15765_2", DocType.COMPARAM_SUBSET),)
cp_iso15765_3_doc_frags = (OdxDocFragment("ISO_15765_3", DocType.COMPARAM_SUBSET),)

#############################
# Base variant of Sensor ECU
#############################

# diag coded types
sensor_diagcodedtypes = {
    "uint8": StandardLengthType(
        base_data_type=DataType.A_UINT32,
        bit_length=8,
    ),
}

sensor_physical_dimensions = {
    "temperature":
        PhysicalDimension(
            odx_id=OdxLinkId("DummySensor.PD.temperature", doc_frags),
            short_name="temperature",
            temperature_exp=1,
        )
}

sensor_units = {
    "celsius":
        Unit(
            odx_id=OdxLinkId("DummySensor.unit.celsius", doc_frags),
            short_name="celsius",
            display_name="°C",
            factor_si_to_unit=1,
            offset_si_to_unit=-273.15,
            physical_dimension_ref=OdxLinkRef.from_id(
                sensor_physical_dimensions["temperature"].odx_id),
        ),
}

# computation methods
sensor_compumethods: dict[str, CompuMethod] = {
    "int_passthrough":
        IdenticalCompuMethod(
            category=CompuCategory.IDENTICAL,
            internal_type=DataType.A_INT32,
            physical_type=DataType.A_INT32),
    "uint_passthrough":
        IdenticalCompuMethod(
            category=CompuCategory.IDENTICAL,
            internal_type=DataType.A_UINT32,
            physical_type=DataType.A_UINT32),
    "float_passthrough":
        IdenticalCompuMethod(
            category=CompuCategory.IDENTICAL,
            internal_type=DataType.A_FLOAT32,
            physical_type=DataType.A_FLOAT32),
}

# data object properties
sensor_dops = {
    "temperature":
        DataObjectProperty(
            odx_id=OdxLinkId("DummySensor.DOP.temperature", doc_frags),
            short_name="temperature",
            diag_coded_type=sensor_diagcodedtypes["uint8"],
            physical_type=PhysicalType(base_data_type=DataType.A_UINT32),
            compu_method=sensor_compumethods["uint_passthrough"],
            #unit_ref=OdxLinkRef.from_id(sensor_units["celsius"].odx_id),
        ),
    "error_code":
        DataObjectProperty(
            odx_id=OdxLinkId("DummySensor.DOP.error_code", doc_frags),
            short_name="error_code",
            diag_coded_type=sensor_diagcodedtypes["uint8"],
            physical_type=PhysicalType(base_data_type=DataType.A_UINT32),
            compu_method=sensor_compumethods["uint_passthrough"],
        ),
    "uint8":
        DataObjectProperty(
            odx_id=OdxLinkId("DummySensor.DOP.uint8", doc_frags),
            short_name="uint8",
            diag_coded_type=sensor_diagcodedtypes["uint8"],
            physical_type=PhysicalType(base_data_type=DataType.A_UINT32),
            compu_method=sensor_compumethods["uint_passthrough"],
        ),
}

# positive responses
sensor_positive_responses = {
    "status_report":
        Response(
            odx_id=OdxLinkId("DummySensor.PR.status_report", doc_frags),
            short_name="status_report",
            response_type=ResponseType.POSITIVE,
            parameters=NamedItemList([
                CodedConstParameter(
                    short_name="sid",
                    diag_coded_type=sensor_diagcodedtypes["uint8"],
                    byte_position=0,
                    coded_value_raw=str(uds.positive_response_id(
                        SID.ReadDataByIdentifier.value)),  # type: ignore[attr-defined]
                ),
                ValueParameter(
                    short_name="temperature",
                    byte_position=1,
                    dop_ref=OdxLinkRef("DummySensor.DOP.temperature", doc_frags),
                ),
                ValueParameter(
                    short_name="error_code",
                    byte_position=2,
                    dop_ref=OdxLinkRef("DummySensor.DOP.error_code", doc_frags),
                ),
            ]),
        ),
}

# negative responses
sensor_negative_responses = {
    "general":
        Response(
            odx_id=OdxLinkId("DummySensor.NR.general_negative_response", doc_frags),
            short_name="general_negative_response",
            response_type=ResponseType.NEGATIVE,
            parameters=NamedItemList([
                CodedConstParameter(
                    short_name="sid",
                    diag_coded_type=sensor_diagcodedtypes["uint8"],
                    byte_position=0,
                    coded_value_raw=str(uds.NegativeResponseId),
                ),
                MatchingRequestParameter(
                    short_name="rq_sid",
                    request_byte_position=0,
                    byte_position=1,
                    byte_length=1,
                ),
                ValueParameter(
                    short_name="response_code",
                    byte_position=2,
                    dop_ref=OdxLinkRef("DummySensor.DOP.error_code", doc_frags),
                ),
            ]),
        ),
}

# requests
sensor_requests = {
    "report_status":
        Request(
            odx_id=OdxLinkId("DummySensor.RQ.report_status", doc_frags),
            short_name="report_status",
            parameters=[
                CodedConstParameter(
                    short_name="sid",
                    diag_coded_type=sensor_diagcodedtypes["uint8"],
                    byte_position=0,
                    coded_value_raw=str(
                        SID.ReadDataByIdentifier  # type: ignore[attr-defined,arg-type]
                        .value),
                ),
                CodedConstParameter(
                    short_name="id",
                    diag_coded_type=sensor_diagcodedtypes["uint8"],
                    byte_position=1,
                    coded_value_raw=str(0x0),
                ),
            ],
        ),
}

# services
sensor_services = {
    "report_status":
        DiagService(
            odx_id=OdxLinkId("DummySensor.service.report_status", doc_frags),
            short_name="report_status",
            # See Table A.1: SEMANTIC at DIAG-COMM (page 321)
            semantic="CURRENTDATA",
            request_ref=OdxLinkRef.from_id(sensor_requests["report_status"].odx_id),
            pos_response_refs=[
                OdxLinkRef.from_id(sensor_positive_responses["status_report"].odx_id),
            ],
            neg_response_refs=[
                OdxLinkRef.from_id(sensor_negative_responses["general"].odx_id),
            ],
        ),
}

sensor_base_diag_data_dictionary_spec = DiagDataDictionarySpec(
    data_object_props=NamedItemList(sensor_dops.values()),
    #unit_spec=UnitSpec(
    #    unit_groups=NamedItemList(None),
    #    units=NamedItemList(sensor_units.values()),
    #    physical_dimensions=NamedItemList(sensor_physical_dimensions.values()),
    #),
    tables=NamedItemList(None),
    structures=NamedItemList(None),
)

# diagnostics layer for the base variant
sensor_base_variant_raw = BaseVariantRaw(
    variant_type=DiagLayerType.BASE_VARIANT,
    odx_id=OdxLinkId("DummySensor.base_variant", doc_frags),
    short_name="DummySensor_base_variant",
    functional_classes=NamedItemList(None),
    diag_data_dictionary_spec=sensor_base_diag_data_dictionary_spec,
    diag_comms_raw=[*sensor_services.values()],
    requests=NamedItemList(sensor_requests.values()),
    positive_responses=NamedItemList(sensor_positive_responses.values()),
    negative_responses=NamedItemList(sensor_negative_responses.values()),
    global_negative_responses=NamedItemList(None),
    additional_audiences=NamedItemList([]),
    parent_refs=[])
sensor_base_variant = BaseVariant(diag_layer_raw=sensor_base_variant_raw)

# diagnostics layer for the ecu variant
sensor_ecu_variant_raw = EcuVariantRaw(
    variant_type=DiagLayerType.ECU_VARIANT,
    odx_id=OdxLinkId("DummySensor.ecu_variant", doc_frags),
    short_name="DummySensor_ecu",
    #diag_data_dictionary_spec=DataObjectProperty(
    #    odx_id=OdxLinkId("DummySensor.DOP.temperature_ecu", doc_frags),
    #    short_name="temperature_ecu",
    #    diag_coded_type=sensor_diagcodedtypes["uint8"],
    #    physical_type=PhysicalType(base_data_type=DataType.A_UINT32),
    #    compu_method=sensor_compumethods["uint_passthrough"],
    #),
    state_charts=NamedItemList(None),
    parent_refs=[
        ParentRef(
            layer_ref=OdxLinkRef.from_id(sensor_base_variant.odx_id),
        )
    ],
)
sensor_ecu_variant = EcuVariant(diag_layer_raw=sensor_ecu_variant_raw)

##################
# Container with all ECUs
##################

# create a "diagnosis layer container" object
sensor_dlc = DiagLayerContainer(
    odx_id=OdxLinkId("DLC.sensor", doc_frags),
    short_name=dlc_short_name,
    admin_data=None,
    company_datas=NamedItemList([
        CompanyData(
            odx_id=OdxLinkId("CD.manufacturerName", doc_frags),
            short_name="manufacturerName",
            roles=[],
            team_members=None,
        )
    ]),
    #minOccurs="0" maxOccurs="1"
    base_variants=NamedItemList([sensor_base_variant]),
    # minOccurs="0" maxOccurs="1"
    ecu_variants=NamedItemList([sensor_ecu_variant]),
)

# read the communication parameters
comparam_subsets = []
odx_cs_dir = pathlib.Path(__file__).parent / "data"
for odx_cs_filename in (
        "ISO_11898_2_DWCAN.odx-cs",
        "ISO_11898_3_DWFTCAN.odx-cs",
        "ISO_15765_2.odx-cs",
        "ISO_15765_3_CPSS.odx-cs",
        "SAE_J2411_SWCAN_CPSS.odx-cs",
):
    odx_cs_root = ElementTree.parse(odx_cs_dir / odx_cs_filename).getroot()
    subset = odx_cs_root.find("COMPARAM-SUBSET")
    if subset is not None:
        category_sn = odxrequire(subset.findtext("SHORT-NAME"))
        context = OdxDocContext(ODX_VERSION,
                                (OdxDocFragment(category_sn, DocType.COMPARAM_SUBSET),))
        comparam_subsets.append(ComparamSubset.from_et(subset, context))

comparam_specs = []
for odx_c_filename in ("UDSOnCAN_CPS.odx-c",):
    odx_c_root = ElementTree.parse(odx_cs_dir / odx_c_filename).getroot()
    subset = odx_c_root.find("COMPARAM-SPEC")
    if subset is not None:
        category_sn = odxrequire(subset.findtext("SHORT-NAME"))
        context = OdxDocContext(ODX_VERSION, (OdxDocFragment(category_sn, DocType.COMPARAM_SPEC),))
        comparam_specs.append(ComparamSpec.from_et(subset, context))

# create a database object
database = Database()
database.short_name = "DummySensor_database"
database._diag_layer_containers = NamedItemList([sensor_dlc])
database._comparam_subsets = NamedItemList(comparam_subsets)
database._comparam_specs = NamedItemList(comparam_specs)

# Create ID mapping and resolve references
database.refresh()
