// Exact Python metadata classification for NDGB transport. No geometry arithmetic.
#define PY_SSIZE_T_CLEAN
#include <Python.h>

static PyObject* classify(PyObject*, PyObject* value) {
    if (!PyList_CheckExact(value) && !PyTuple_CheckExact(value)) Py_RETURN_NONE;
    PyObject* sequence = PySequence_Fast(value, "Expected sequence");
    if (!sequence) return nullptr;
    const Py_ssize_t count = PySequence_Fast_GET_SIZE(sequence);
    if (!count) { Py_DECREF(sequence); Py_RETURN_NONE; }
    PyObject** items = PySequence_Fast_ITEMS(sequence);
    PyObject* first = items[0];
    bool strings = true, booleans = true, repeat = true;
    for (Py_ssize_t i = 0; i < count; ++i) {
        PyObject* item = items[i];
        strings &= item == Py_None || PyUnicode_CheckExact(item);
        booleans &= PyBool_Check(item);
        if (repeat) {
            if (Py_TYPE(item) != Py_TYPE(first)) repeat = false;
            else {
                const int equal = PyObject_RichCompareBool(item, first, Py_EQ);
                if (equal < 0) { Py_DECREF(sequence); return nullptr; }
                repeat = equal != 0;
            }
        }
    }
    PyObject* result = nullptr;
    if (repeat) result = Py_BuildValue("(sO)", "repeat", first);
    else if (booleans) result = Py_BuildValue("(sO)", "bool", value);
    else if (strings) {
        PyObject* lookup = PyDict_New();
        PyObject* table = PyList_New(0);
        PyObject* indices = PyList_New(count);
        if (!lookup || !table || !indices) goto failed;
        for (Py_ssize_t i = 0; i < count; ++i) {
            PyObject* index = PyDict_GetItemWithError(lookup, items[i]);
            if (!index) {
                if (PyErr_Occurred()) goto failed;
                index = PyLong_FromSsize_t(PyList_GET_SIZE(table));
                if (!index) goto failed;
                if (PyDict_SetItem(lookup, items[i], index) < 0 || PyList_Append(table, items[i]) < 0) {
                    Py_DECREF(index); goto failed;
                }
            } else Py_INCREF(index);
            PyList_SET_ITEM(indices, i, index);
        }
        result = Py_BuildValue("(sOO)", "table", table, indices);
    failed:
        Py_XDECREF(lookup); Py_XDECREF(table); Py_XDECREF(indices);
    } else { result = Py_None; Py_INCREF(result); }
    Py_DECREF(sequence);
    return result;
}

static PyMethodDef methods[] = {
    {"classify", classify, METH_O, "Classify an exact string/bool metadata column."},
    {nullptr, nullptr, 0, nullptr}
};
static PyModuleDef module = {PyModuleDef_HEAD_INIT, "_geometry_columns_native", nullptr, -1, methods};
PyMODINIT_FUNC PyInit__geometry_columns_native() { return PyModule_Create(&module); }
