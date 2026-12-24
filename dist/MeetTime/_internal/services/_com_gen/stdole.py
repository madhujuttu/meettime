from enum import IntFlag

import comtypes.gen._00020430_0000_0000_C000_000000000046_0_2_0 as __wrapper_module__
from comtypes.gen._00020430_0000_0000_C000_000000000046_0_2_0 import (
    Gray, OLE_CANCELBOOL, OLE_YSIZE_HIMETRIC, OLE_OPTEXCLUSIVE,
    FONTBOLD, _check_version, IPictureDisp, IPicture, CoClass, Color,
    GUID, FONTSIZE, FONTNAME, EXCEPINFO, OLE_ENABLEDEFAULTBOOL,
    OLE_XSIZE_CONTAINER, OLE_YSIZE_PIXELS, Picture,
    OLE_YPOS_CONTAINER, StdFont, BSTR, _lcid, FontEvents, Font,
    typelib_path, IFontDisp, OLE_YSIZE_CONTAINER, Unchecked,
    DISPPROPERTY, Monochrome, IEnumVARIANT, OLE_HANDLE, IUnknown,
    DISPPARAMS, OLE_YPOS_HIMETRIC, OLE_XPOS_CONTAINER, FONTUNDERSCORE,
    OLE_COLOR, DISPMETHOD, OLE_XSIZE_PIXELS, FONTITALIC, COMMETHOD,
    OLE_XSIZE_HIMETRIC, OLE_XPOS_HIMETRIC, IFont, VgaColor,
    OLE_XPOS_PIXELS, Library, VARIANT_BOOL, StdPicture,
    FONTSTRIKETHROUGH, dispid, IFontEventsDisp, OLE_YPOS_PIXELS,
    IDispatch, HRESULT, Checked, Default
)


class OLE_TRISTATE(IntFlag):
    Unchecked = 0
    Checked = 1
    Gray = 2


class LoadPictureConstants(IntFlag):
    Default = 0
    Monochrome = 1
    VgaColor = 2
    Color = 4


__all__ = [
    'Gray', 'Monochrome', 'OLE_CANCELBOOL', 'OLE_YSIZE_HIMETRIC',
    'OLE_HANDLE', 'OLE_OPTEXCLUSIVE', 'OLE_YPOS_HIMETRIC', 'FONTBOLD',
    'OLE_XPOS_CONTAINER', 'FONTUNDERSCORE', 'IPictureDisp',
    'OLE_COLOR', 'OLE_TRISTATE', 'IPicture', 'Color',
    'OLE_XSIZE_PIXELS', 'FONTITALIC', 'FONTSIZE',
    'OLE_XSIZE_HIMETRIC', 'OLE_XPOS_HIMETRIC', 'FONTNAME',
    'OLE_ENABLEDEFAULTBOOL', 'IFont', 'VgaColor',
    'OLE_XSIZE_CONTAINER', 'OLE_YSIZE_PIXELS', 'Picture',
    'OLE_YPOS_CONTAINER', 'StdFont', 'OLE_XPOS_PIXELS', 'Library',
    'LoadPictureConstants', 'FontEvents', 'Font', 'StdPicture',
    'typelib_path', 'IFontDisp', 'FONTSTRIKETHROUGH',
    'IFontEventsDisp', 'OLE_YPOS_PIXELS', 'OLE_YSIZE_CONTAINER',
    'Checked', 'Unchecked', 'Default'
]

